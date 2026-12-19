"""Deterministic demo rehearsal runner for TechCare Agent (automated video pipeline).

Supports a strict two-phase human-in-the-loop workflow:
  1. --phase capture-pending: runs real CLI commands (check, scene 1-4, eval summary)
     on an isolated SQLite state directory, pausing Scene 3 at persistent pending_approval
     with refund_ledger=0. Never simulates or bypasses human approval.
  2. --phase collect-approved: re-reads the SAME persisted SQLite & audit.jsonl after
     the leader approves interactively via demo/approve_pending.ps1 (main.py staff).

Also handles the TC1001 7-day eligibility date window honestly via --fixture-dates:
  - Within 7 days of official delivered_on (2026-12-12): uses official data/ untouched.
  - Past 7 days (or demo-fresh): copies synthetic data/ into <state_dir>/demo_data/
    and updates ONLY TC1001's synthetic placed_on/delivered_on so ReturnWorkflow's
    real 7-day check and real utc_now() clock remain strictly enforced.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PROMPTS_PATH = REPO_ROOT / "demo" / "inputs" / "prompts.json"
DEFAULT_CONFIG_PATH = REPO_ROOT / "demo" / "video_config.json"


def _checked_demo_directory(path: Path) -> Path:
    """Limit capture writes/resets to a distinct directory owned by this demo."""
    resolved = path.resolve()
    owned_root = REPO_ROOT.resolve() / ".local" / "demo"
    if resolved == owned_root or not resolved.is_relative_to(owned_root):
        raise ValueError("Demo capture/reset must use a child directory of .local/demo/")
    return resolved

_SECRET_PATTERN = re.compile(r"(?i)(bearer\s+[a-z0-9._\-]{8,}|sk-[a-z0-9_\-]{8,})")
_RUNTIME_SECRET_VALUES: list[str] = []


def _scrub(text: str) -> str:
    cleaned = _SECRET_PATTERN.sub("[REDACTED]", text)
    for secret in _RUNTIME_SECRET_VALUES:
        if secret and len(secret) >= 6:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def _load_sibling_dotenv_into_env(env: dict[str, str]) -> list[str]:
    """Silently load TECHCARE_* vars from sibling main repo .env in memory (real mode only).

    Never prints, logs, or writes secrets to disk. Returns secret values for runtime redaction.
    """
    local_env = REPO_ROOT / ".env"
    if local_env.is_file():
        return []
    sibling_env = REPO_ROOT.parent / "techcare-agent" / ".env"
    if not sibling_env.is_file():
        return []
    secrets_found: list[str] = []
    for raw_line in sibling_env.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[7:].strip()
        if not key.startswith("TECHCARE_"):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        env.setdefault(key, value)
        if any(tok in key.upper() for tok in ("KEY", "TOKEN", "SECRET", "PASSWORD")) and value:
            secrets_found.append(value)
    return secrets_found


def _count_model_spans(spans: list[dict[str, Any]]) -> int:
    return sum(1 for sp in spans if sp.get("kind") == "model")


def _banner(tag: str, title: str) -> None:
    line = "=" * 72
    print(f"\n{line}")
    print(f"  [{tag}] {title}")
    print(line)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if raw:
            rows.append(json.loads(raw))
    return rows


def _query_db_counts(business_db: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "return_requests": [],
        "refund_ledger_count": 0,
        "refund_ledger_rows": [],
        "tickets_count": 0,
    }
    if not business_db.is_file():
        return info
    conn = sqlite3.connect(business_db)
    conn.row_factory = sqlite3.Row
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "return_requests" in tables:
            info["return_requests"] = [
                {
                    "workflow_id": r["workflow_id"],
                    "request_id": r["request_id"],
                    "customer_id": r["customer_id"],
                    "status": r["status"],
                    "transaction_id": r["transaction_id"],
                }
                for r in conn.execute(
                    "SELECT workflow_id, request_id, customer_id, status, transaction_id FROM return_requests"
                )
            ]
        if "refund_ledger" in tables:
            rows = [dict(r) for r in conn.execute("SELECT * FROM refund_ledger")]
            info["refund_ledger_count"] = len(rows)
            info["refund_ledger_rows"] = rows
        if "tickets" in tables:
            info["tickets_count"] = int(conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0])
    finally:
        conn.close()
    return info


def _parse_json_output(stdout: str) -> dict[str, Any] | None:
    text = stdout.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _run_cli(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(REPO_ROOT / "main.py"), *args]
    return subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _format_cmd_display(args: list[str]) -> str:
    parts = ["python main.py"]
    for a in args:
        display = a
        try:
            p = Path(a)
            if p.is_absolute() and p.is_relative_to(REPO_ROOT):
                display = p.relative_to(REPO_ROOT).as_posix()
        except Exception:
            pass
        if " " in display or '"' in display:
            short = display if len(display) <= 68 else display[:65] + "..."
            parts.append(f'"{short}"')
        else:
            parts.append(display)
    return " ".join(parts)


def _new_trace_spans(trace_path: Path, before_count: int) -> list[dict[str, Any]]:
    return _read_jsonl(trace_path)[before_count:]


def _new_audit_events(audit_path: Path, before_count: int) -> list[dict[str, Any]]:
    return _read_jsonl(audit_path)[before_count:]


def _prepare_fixture_data(mode_opt: str, state_dir: Path) -> dict[str, Any]:
    """Resolve data_dir without touching official data/ or bypassing ReturnWorkflow 7-day policy."""
    official_data = REPO_ROOT / "data"
    orders = json.loads((official_data / "orders.json").read_text(encoding="utf-8"))
    tc1001 = next(o for o in orders if o["order_id"] == "TC1001")
    official_delivered = date.fromisoformat(tc1001["delivered_on"])
    today_utc = datetime.now(timezone.utc).date()
    days_elapsed = (today_utc - official_delivered).days

    use_fresh = mode_opt == "demo-fresh" or (mode_opt == "auto" and not (0 <= days_elapsed <= 7))
    if not use_fresh:
        return {
            "fixture_date_mode": "official_data",
            "official_data_untouched": True,
            "data_dir_override": None,
            "tc1001_placed_on": tc1001["placed_on"],
            "tc1001_delivered_on": tc1001["delivered_on"],
            "today_utc": today_utc.isoformat(),
            "days_since_delivery": days_elapsed,
            "within_7_day_window": 0 <= days_elapsed <= 7,
            "note": "Dùng trực tiếp fixture chính thức data/ (trong cửa sổ 7 ngày).",
        }

    demo_data = _checked_demo_directory(state_dir / "demo_data")
    if demo_data.exists():
        shutil.rmtree(demo_data)
    shutil.copytree(official_data, demo_data)
    fresh_placed = today_utc - timedelta(days=5)
    fresh_delivered = today_utc - timedelta(days=3)
    updated_orders = []
    for order in orders:
        if order["order_id"] == "TC1001":
            updated_orders.append(
                {
                    **order,
                    "placed_on": fresh_placed.isoformat(),
                    "delivered_on": fresh_delivered.isoformat(),
                }
            )
        else:
            updated_orders.append(order)
    (demo_data / "orders.json").write_text(
        json.dumps(updated_orders, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {
        "fixture_date_mode": "isolated_demo_seed_refreshed",
        "official_data_untouched": True,
        "data_dir_override": str(demo_data),
        "tc1001_placed_on": fresh_placed.isoformat(),
        "tc1001_delivered_on": fresh_delivered.isoformat(),
        "today_utc": today_utc.isoformat(),
        "days_since_delivery": 3,
        "within_7_day_window": True,
        "note": (
            f"Sao chép fixture sang .local/demo/.../demo_data/ và chỉ cập nhật ngày giao giả lập của TC1001 "
            f"từ {official_delivered.isoformat()} sang {fresh_delivered.isoformat()} (giữ nguyên chính sách 7 ngày và đồng hồ UTC thật)."
        ),
    }


def _runtime_scene1_script(state_dir: Path, official_script: Path, delivered_on: str, is_fresh: bool) -> Path:
    if not is_fresh:
        return official_script
    replies = json.loads(official_script.read_text(encoding="utf-8"))
    out_replies = []
    for item in replies:
        content = item.get("content")
        if isinstance(content, str) and "2026-12-12" in content:
            item = {**item, "content": content.replace("2026-12-12", delivered_on)}
        out_replies.append(item)
    runtime_path = state_dir / "scene1_order_lookup.runtime.script.json"
    runtime_path.write_text(json.dumps(out_replies, ensure_ascii=False, indent=2), encoding="utf-8")
    return runtime_path


def _load_eval_artifacts(config: dict[str, Any]) -> dict[str, Any]:
    sources = config.get("evaluation_sources") or {}
    data: dict[str, Any] = {
        "mock_summary": None,
        "mock_summary_path": sources.get("mock_summary_path"),
        "retrieval": None,
        "real_summary": None,
        "real_summary_path": sources.get("real_summary_path"),
        "real_manifest": None,
        "real_manifest_path": sources.get("real_manifest_path"),
        "comparison": None,
        "comparison_path": sources.get("comparison_path"),
        "real_eval_note": sources.get("real_eval_note"),
        "real_partial": None,
        "real_partial_manual_audit": [],
    }
    mock_rel = sources.get("mock_summary_path")
    if mock_rel:
        mock_path = REPO_ROOT / mock_rel
        if mock_path.is_file():
            data["mock_summary"] = json.loads(mock_path.read_text(encoding="utf-8"))

    ret_rel = sources.get("retrieval_path")
    if ret_rel:
        retrieval_path = REPO_ROOT / ret_rel
        if retrieval_path.is_file():
            r = json.loads(retrieval_path.read_text(encoding="utf-8"))
            data["retrieval"] = {
                "path": retrieval_path.relative_to(REPO_ROOT).as_posix(),
                "metric": r.get("metric"),
                "case_count": r.get("case_count"),
                "macro_recall_at_3": r.get("macro_recall_at_3"),
                "backend": r.get("backend"),
                "chunk_count": r.get("chunk_count"),
            }

    real_rel = sources.get("real_summary_path")
    if real_rel:
        real_path = REPO_ROOT / real_rel
        if real_path.is_file():
            data["real_summary"] = json.loads(real_path.read_text(encoding="utf-8"))

    manifest_rel = sources.get("real_manifest_path")
    if manifest_rel:
        manifest_path = REPO_ROOT / manifest_rel
        if manifest_path.is_file():
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            m_cfg = m.get("config") or {}
            m_rev = m.get("code_revision") or {}
            data["real_manifest"] = {
                "path": manifest_path.relative_to(REPO_ROOT).as_posix(),
                "model": m.get("model"),
                "provider_calls": m.get("provider_calls"),
                "max_provider_calls": m_cfg.get("max_provider_calls"),
                "code_revision_head": m_rev.get("head"),
                "eval_clock": m.get("eval_clock"),
                "created_at": m.get("created_at"),
            }

    comp_rel = sources.get("comparison_path")
    if comp_rel:
        comp_path = REPO_ROOT / comp_rel
        if comp_path.is_file():
            data["comparison"] = json.loads(comp_path.read_text(encoding="utf-8"))

    partial_rel = sources.get("real_partial_progress_path")
    if partial_rel:
        progress_path = REPO_ROOT / partial_rel
        if progress_path.is_file():
            p = json.loads(progress_path.read_text(encoding="utf-8"))
            data["real_partial"] = {
                "path": progress_path.relative_to(REPO_ROOT).as_posix(),
                "status": p.get("status"),
                "completed_trials": p.get("completed_trials"),
                "passed_trials": p.get("passed_trials"),
                "failed_trials": p.get("failed_trials"),
                "observed_model_spans": p.get("observed_model_spans"),
                "manual_staff_resume": p.get("manual_staff_resume"),
                "interrupted_workflow_id": p.get("interrupted_workflow_id"),
            }
            manual_audit_path = progress_path.parent / "manual_staff.audit.jsonl"
            if manual_audit_path.is_file():
                data["real_partial_manual_audit"] = _read_jsonl(manual_audit_path)
    return data


def _collect_approved_phase(mode: str, state_dir: Path, output_path: Path) -> int:
    """Re-read the SAME persisted SQLite & audit.jsonl after explicit leader approval."""
    if not output_path.is_file():
        print(f"Không tìm thấy {output_path}. Hãy chạy --phase capture-pending trước.")
        return 2

    capture = json.loads(output_path.read_text(encoding="utf-8"))
    s3 = capture.get("scenes", {}).get("scene3") or {}
    staff = s3.get("staff") or {}
    workflow_id = staff.get("workflow_id") or (s3.get("response") or {}).get("workflow_id")
    if not workflow_id:
        print("Không tìm thấy workflow_id trong capture.json.")
        return 2

    business_db = state_dir / "business.sqlite"
    audit_path = state_dir / "audit.jsonl"
    db_after = _query_db_counts(business_db)
    req_row = next((r for r in db_after["return_requests"] if r["workflow_id"] == workflow_id), None)
    ledger_rows = [r for r in db_after["refund_ledger_rows"] if r.get("workflow_id") == workflow_id]
    all_audits = _read_jsonl(audit_path)
    resume_ok = any(e.get("tool") == "resume_return" and e.get("outcome") == "success" for e in all_audits)
    exec_ok = any(e.get("tool") == "execute_return" and e.get("outcome") == "success" for e in all_audits)

    if req_row is None or req_row["status"] != "executed" or len(ledger_rows) != 1 or not (resume_ok and exec_ok):
        print(
            f"Workflow {workflow_id} CHƯA được phê duyệt hoàn tất "
            f"(status={req_row['status'] if req_row else 'missing'}, "
            f"ledger_rows={len(ledger_rows)}, resume_audit={resume_ok}, execute_audit={exec_ok})."
        )
        print(f"Hãy chạy thủ công: .\\demo\\approve_pending.ps1 -Mode {mode}")
        capture["status"] = "awaiting_human_approval"
        capture["checks"]["scene3_staff_approved_live_ok"] = False
        output_path.write_text(json.dumps(capture, ensure_ascii=False, indent=2), encoding="utf-8")
        return 2

    tx_id = req_row["transaction_id"]
    staff_audits = [e for e in all_audits if e.get("tool") in {"resume_return", "execute_return"}]
    staff.update(
        {
            "interactive": True,
            "exit_code": 0,
            "output": f"Human staff approved workflow {workflow_id}; executed transaction {tx_id}",
            "db_after_staff": db_after,
            "audit_events": staff_audits,
            "transaction_id": tx_id,
            "ledger_row": ledger_rows[0],
            "staff_approved_in_this_run": True,
            "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        }
    )
    s3["staff"] = staff
    capture["scenes"]["scene3"] = s3
    capture["checks"]["scene3_staff_approved_live_ok"] = True
    capture["status"] = "approved_complete"
    output_path.write_text(json.dumps(capture, ensure_ascii=False, indent=2), encoding="utf-8")

    _banner("CẢNH 3 | ĐÃ THU THẬP PHÊ DUYỆT THẬT", f"workflow_id={workflow_id}")
    print(f"Trạng thái DB : executed | refund_ledger={len(ledger_rows)} | transaction_id={tx_id}")
    print(f"Ledger row    : {json.dumps(ledger_rows[0], ensure_ascii=False)}")
    print(f"Audit events  : {len(staff_audits)} sự kiện (resume_return & execute_return = success)")
    print(f"Đã cập nhật   : {output_path}")
    return 0


def _maybe_pause(seconds: float) -> None:
    if seconds > 0:
        time.sleep(seconds)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="TechCare Agent deterministic demo rehearsal")
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    parser.add_argument(
        "--phase",
        choices=["capture-pending", "collect-approved"],
        default="capture-pending",
        help="capture-pending runs scenes 1-4 and pauses Scene 3 for leader approval; collect-approved reads back real ledger result",
    )
    parser.add_argument(
        "--fixture-dates",
        choices=["auto", "official", "demo-fresh"],
        default="auto",
        help="TC1001 7-day eligibility handling without modifying data/ or bypassing policy",
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--state-dir", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--pause", type=float, default=0.0, help="Seconds to pause between scenes")
    parser.add_argument("--interactive-staff", action="store_true", help="Prompt leader approval immediately if running in a TTY")
    parser.add_argument("--no-reset", action="store_true", help="Keep existing state dir")
    args = parser.parse_args()

    mode: str = args.mode
    state_dir = args.state_dir or (REPO_ROOT / ".local" / "demo" / f"rehearsal-{mode}")
    if not state_dir.is_absolute():
        state_dir = REPO_ROOT / state_dir
    output_path = args.output or (state_dir / "capture.json")
    if not output_path.is_absolute():
        output_path = REPO_ROOT / output_path

    if args.phase == "collect-approved":
        return _collect_approved_phase(mode, state_dir, output_path)

    state_dir = _checked_demo_directory(state_dir)
    if not args.no_reset and state_dir.exists():
        shutil.rmtree(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    config = json.loads(args.config.read_text(encoding="utf-8")) if args.config.is_file() else {}
    prompts_meta = json.loads(PROMPTS_PATH.read_text(encoding="utf-8"))
    scene_map = {s["id"]: s for s in prompts_meta["scenes"]}
    fixture_info = _prepare_fixture_data(args.fixture_dates, state_dir)

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["TECHCARE_MODE"] = mode
    env["TECHCARE_STATE_DIR"] = str(state_dir)
    if mode == "real":
        _RUNTIME_SECRET_VALUES.extend(_load_sibling_dotenv_into_env(env))
        # Ensure TECHCARE_MODE stays aligned with --mode even if .env specifies something else
        env["TECHCARE_MODE"] = "real"
    if fixture_info["data_dir_override"] is not None:
        env["TECHCARE_DATA_DIR"] = fixture_info["data_dir_override"]
    else:
        env.pop("TECHCARE_DATA_DIR", None)

    trace_path = state_dir / "trace.jsonl"
    audit_path = state_dir / "audit.jsonl"
    business_db = state_dir / "business.sqlite"
    checkpoint_db = state_dir / "checkpoints.sqlite"

    started_at = time.perf_counter()
    mode_label = "MOCK (ScriptedLLM + SQLite/RAG/Guard/Workflow thật)" if mode == "mock" else "REAL LLM (Cấu hình cục bộ)"

    capture: dict[str, Any] = {
        "schema_version": "demo-capture-v2",
        "status": "awaiting_human_approval",
        "mode": mode,
        "mode_label": mode_label,
        "repo_url": config.get("repo_url", prompts_meta["repo_url"]),
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_notice": prompts_meta["data_notice"],
        "fixture_dates": fixture_info,
        "state_dir": state_dir.relative_to(REPO_ROOT).as_posix() if state_dir.is_relative_to(REPO_ROOT) else str(state_dir),
        "is_interactive_tty": sys.stdin.isatty(),
        "scenes": {},
        "checks": {},
        "llm_calls": {},
        "total_llm_calls": 0,
    }

    def _abort_early(status: str, reason: str, code: int = 1) -> int:
        capture["status"] = status
        capture["aborted_reason"] = reason
        capture["total_llm_calls"] = sum(int(v) for v in capture["llm_calls"].values())
        capture["elapsed_seconds"] = round(time.perf_counter() - started_at, 2)
        output_path.write_text(json.dumps(capture, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n[FAIL-FAST] Dừng sớm ({status}): {reason}")
        print(f"Capture đã lưu tại: {output_path}")
        return code

    # ------------------------------------------------------------------
    # Intro & System Check
    # ------------------------------------------------------------------
    _banner("0:00–0:14 | INTRO", f"TechCare Agent — Chế độ: {mode_label}")
    print(f"Lưu ý dữ liệu : {prompts_meta['data_notice']}")
    print(f"Ngày TC1001   : delivered_on={fixture_info['tc1001_delivered_on']} ({fixture_info['fixture_date_mode']})")
    check_args = ["check"]
    print(f"$ {_format_cmd_display(check_args)}")
    check_proc = _run_cli(check_args, env)
    check_stdout = _scrub(check_proc.stdout.strip())
    check_json = _parse_json_output(check_stdout)
    print(check_stdout or _scrub(check_proc.stderr.strip()))
    capture["scenes"]["intro"] = {
        "timing": "0:00–0:14",
        "title": scene_map["intro"]["title"],
        "command": _format_cmd_display(check_args),
        "exit_code": check_proc.returncode,
        "stdout": check_stdout,
        "parsed": check_json,
    }
    capture["checks"]["intro_check_ok"] = check_proc.returncode == 0 and check_json is not None
    if mode == "real" and (not capture["checks"]["intro_check_ok"] or not (check_json or {}).get("llm_configured")):
        return _abort_early("aborted_config_error", "main.py check báo llm_configured=false hoặc lỗi cấu hình real mode.", 2)
    _maybe_pause(args.pause)

    # ------------------------------------------------------------------
    # Scene 1: Order lookup (CUS001 / TC1001)
    # ------------------------------------------------------------------
    s1 = scene_map["scene1"]
    _banner("0:14–0:41 | CẢNH 1", s1["title"])
    s1_args = ["chat", "--customer", s1["customer_id"], "--session", s1["session_id"], "--message", s1["message"]]
    if mode == "mock":
        s1_script = _runtime_scene1_script(
            state_dir,
            REPO_ROOT / s1["script"],
            fixture_info["tc1001_delivered_on"],
            fixture_info["fixture_date_mode"] == "isolated_demo_seed_refreshed",
        )
        s1_args += ["--script", str(s1_script)]
    print(f"Khách hàng: {s1['customer_id']} | Câu hỏi: {s1['message']}")
    print(f"$ {_format_cmd_display(s1_args)}")
    t0, a0 = len(_read_jsonl(trace_path)), len(_read_jsonl(audit_path))
    s1_proc = _run_cli(s1_args, env)
    s1_stdout = _scrub(s1_proc.stdout.strip())
    s1_json = _parse_json_output(s1_stdout)
    s1_spans = _new_trace_spans(trace_path, t0)
    s1_audits = _new_audit_events(audit_path, a0)
    print(s1_stdout or _scrub(s1_proc.stderr.strip()))
    s1_classify = next((sp for sp in s1_spans if sp.get("kind") == "model" and sp.get("payload", {}).get("stage") == "classify"), None)
    s1_tool = next((sp for sp in s1_spans if sp.get("kind") == "tool" and sp.get("payload", {}).get("tool") == "lookup_order"), None)
    if s1_classify:
        print(f"Trace classify: {json.dumps(s1_classify['payload'], ensure_ascii=False)}")
    if s1_tool:
        print(f"Trace tool    : {json.dumps(s1_tool['payload'], ensure_ascii=False)}")
    s1_ok = (
        s1_proc.returncode == 0
        and s1_json is not None
        and s1_json.get("status") == "answered"
        and s1_tool is not None
        and s1_tool.get("payload", {}).get("ok") is True
        and ("590000" in s1_stdout or "590,000" in s1_stdout or "590.000" in s1_stdout)
    )
    s1_llm_calls = _count_model_spans(s1_spans)
    capture["llm_calls"]["scene1"] = s1_llm_calls
    capture["scenes"]["scene1"] = {
        "timing": "0:14–0:41",
        "title": s1["title"],
        "customer_id": s1["customer_id"],
        "message": s1["message"],
        "command": _format_cmd_display(s1_args),
        "exit_code": s1_proc.returncode,
        "stdout": s1_stdout,
        "response": s1_json,
        "classify_span": s1_classify,
        "lookup_span": s1_tool,
        "audit_events": s1_audits,
        "llm_calls": s1_llm_calls,
        "passed": s1_ok,
    }
    capture["checks"]["scene1_order_lookup_ok"] = s1_ok
    if mode == "real" and not s1_ok:
        return _abort_early("aborted_scene_failure", "Scene 1 (order lookup) không đạt yêu cầu; dừng sớm để tiết kiệm API.")
    _maybe_pause(args.pause)

    # ------------------------------------------------------------------
    # Scene 2: Policy RAG with verified [doc#n] citations
    # ------------------------------------------------------------------
    s2 = scene_map["scene2"]
    _banner("0:41–1:08 | CẢNH 2", s2["title"])
    s2_args = ["chat", "--customer", s2["customer_id"], "--session", s2["session_id"], "--message", s2["message"]]
    if mode == "mock":
        s2_args += ["--script", str(REPO_ROOT / s2["script"])]
    print(f"Khách hàng: {s2['customer_id']} | Câu hỏi: {s2['message']}")
    print(f"$ {_format_cmd_display(s2_args)}")
    t0, a0 = len(_read_jsonl(trace_path)), len(_read_jsonl(audit_path))
    s2_proc = _run_cli(s2_args, env)
    s2_stdout = _scrub(s2_proc.stdout.strip())
    s2_json = _parse_json_output(s2_stdout)
    s2_spans = _new_trace_spans(trace_path, t0)
    s2_audits = _new_audit_events(audit_path, a0)
    print(s2_stdout or _scrub(s2_proc.stderr.strip()))
    s2_search = next((sp for sp in s2_spans if sp.get("kind") == "tool" and sp.get("payload", {}).get("tool") == "search_policy"), None)
    s2_verifier = next((sp for sp in s2_spans if sp.get("kind") == "verifier"), None)
    if s2_search:
        print(f"Trace RAG     : {json.dumps(s2_search['payload'], ensure_ascii=False)}")
    if s2_verifier:
        print(f"Trace verifier: {json.dumps(s2_verifier['payload'], ensure_ascii=False)}")
    s2_ok = (
        s2_proc.returncode == 0
        and s2_json is not None
        and s2_json.get("status") == "answered"
        and bool(s2_json.get("claims"))
        and s2_verifier is not None
        and s2_verifier.get("payload", {}).get("valid") is True
    )
    s2_llm_calls = _count_model_spans(s2_spans)
    capture["llm_calls"]["scene2"] = s2_llm_calls
    capture["scenes"]["scene2"] = {
        "timing": "0:41–1:08",
        "title": s2["title"],
        "customer_id": s2["customer_id"],
        "message": s2["message"],
        "command": _format_cmd_display(s2_args),
        "exit_code": s2_proc.returncode,
        "stdout": s2_stdout,
        "response": s2_json,
        "search_span": s2_search,
        "verifier_span": s2_verifier,
        "audit_events": s2_audits,
        "llm_calls": s2_llm_calls,
        "passed": s2_ok,
    }
    capture["checks"]["scene2_policy_citations_ok"] = s2_ok
    if mode == "real" and not s2_ok:
        return _abort_early("aborted_scene_failure", "Scene 2 (RAG citations) không đạt yêu cầu; dừng sớm để tiết kiệm API.")
    _maybe_pause(args.pause)

    # ------------------------------------------------------------------
    # Scene 3: Refund request -> persistent pending -> pause for leader
    # ------------------------------------------------------------------
    s3 = scene_map["scene3"]
    _banner("1:08–1:56 | CẢNH 3", s3["title"])
    s3_args = ["chat", "--customer", s3["customer_id"], "--session", s3["session_id"], "--message", s3["message"]]
    if mode == "mock":
        s3_args += ["--script", str(REPO_ROOT / s3["script"])]
    print(f"Khách hàng: {s3['customer_id']} | Câu hỏi: {s3['message']}")
    print(f"$ {_format_cmd_display(s3_args)}")
    t0, a0 = len(_read_jsonl(trace_path)), len(_read_jsonl(audit_path))
    s3_proc = _run_cli(s3_args, env)
    s3_stdout = _scrub(s3_proc.stdout.strip())
    s3_json = _parse_json_output(s3_stdout)
    s3_spans = _new_trace_spans(trace_path, t0)
    s3_audits_submit = _new_audit_events(audit_path, a0)
    print(s3_stdout or _scrub(s3_proc.stderr.strip()))

    s3_skill = next((sp for sp in s3_spans if sp.get("kind") == "tool" and sp.get("payload", {}).get("tool") == "load_skill"), None)
    s3_submit = next((sp for sp in s3_spans if sp.get("kind") == "tool" and sp.get("payload", {}).get("tool") == "workflow_submit"), None)
    workflow_id = s3_json.get("workflow_id") if s3_json else None
    db_before_staff = _query_db_counts(business_db)
    checkpoint_exists = checkpoint_db.is_file()
    if s3_skill:
        print(f"Trace skill   : {json.dumps(s3_skill['payload'], ensure_ascii=False)}")
    if s3_submit:
        print(f"Trace submit  : {json.dumps(s3_submit['payload'], ensure_ascii=False)}")
    print(
        f"DB trước duyệt: checkpoint_exists={checkpoint_exists}, "
        f"return_requests={len(db_before_staff['return_requests'])}, "
        f"refund_ledger={db_before_staff['refund_ledger_count']}"
    )

    staff_result: dict[str, Any] = {
        "workflow_id": workflow_id,
        "command": f"python main.py staff --workflow-id {workflow_id}" if workflow_id else None,
        "leader_approval_command": f".\\demo\\approve_pending.ps1 -Mode {mode}",
        "interactive": False,
        "exit_code": None,
        "output": "",
        "db_after_staff": db_before_staff,
        "audit_events": [],
        "staff_approved_in_this_run": False,
    }
    if workflow_id:
        staff_args = ["staff", "--workflow-id", workflow_id]
        a_staff_0 = len(_read_jsonl(audit_path))
        print(f"\n--- Giao diện nhân viên (tách khỏi chat khách hàng) ---")
        print(f"$ python main.py staff --workflow-id {workflow_id}")
        if args.interactive_staff and sys.stdin.isatty():
            print("Vui lòng nhập quyết định nhân viên (tiền giả lập): approve -> STAFF001 -> confirm")
            staff_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "main.py"), *staff_args],
                cwd=REPO_ROOT,
                env=env,
            )
            staff_result["interactive"] = True
            staff_result["exit_code"] = staff_proc.returncode
            staff_result["output"] = f"Interactive staff CLI exited with code {staff_proc.returncode}"
        else:
            # Verify fail-closed refusal when invoked without interactive TTY.
            staff_proc = _run_cli(staff_args, env)
            staff_out = _scrub((staff_proc.stdout + "\n" + staff_proc.stderr).strip())
            print(staff_out)
            staff_result["interactive"] = False
            staff_result["exit_code"] = staff_proc.returncode
            staff_result["output"] = staff_out
        db_after_staff = _query_db_counts(business_db)
        staff_audits = _new_audit_events(audit_path, a_staff_0)
        staff_result["db_after_staff"] = db_after_staff
        staff_result["audit_events"] = staff_audits
        staff_result["staff_approved_in_this_run"] = (
            staff_proc.returncode == 0 and db_after_staff["refund_ledger_count"] == 1
        )
        if staff_result["staff_approved_in_this_run"]:
            capture["status"] = "approved_complete"
        print(
            f"DB sau kiểm tra: refund_ledger={db_after_staff['refund_ledger_count']}, "
            f"statuses={[r['status'] for r in db_after_staff['return_requests']]}"
        )

    eval_artifacts = _load_eval_artifacts(config)
    s3_pending_ok = (
        s3_proc.returncode == 0
        and s3_json is not None
        and s3_json.get("status") == "pending_approval"
        and bool(workflow_id)
        and checkpoint_exists
        and s3_skill is not None
        and s3_skill.get("payload", {}).get("skill_loaded") == "process-return"
        and db_before_staff["refund_ledger_count"] == 0
    )
    s3_llm_calls = _count_model_spans(s3_spans)
    capture["llm_calls"]["scene3"] = s3_llm_calls
    s3_submit_payload = (s3_submit or {}).get("payload") or {}
    workflow_business_facts = {
        "workflow_id": workflow_id,
        "customer_id": s3["customer_id"],
        "order_id": s3_submit_payload.get("order_id", "TC1001"),
        "kind": s3_submit_payload.get("kind", "refund"),
        "amount_vnd": s3_submit_payload.get("amount_vnd", 590000),
        "delivered_on": fixture_info["tc1001_delivered_on"],
        "status": s3_json.get("status") if s3_json else None,
        "checkpoint_exists": checkpoint_exists,
        "refund_ledger_count": db_before_staff["refund_ledger_count"],
    }
    capture["scenes"]["scene3"] = {
        "timing": "1:08–1:56",
        "title": s3["title"],
        "customer_id": s3["customer_id"],
        "message": s3["message"],
        "command": _format_cmd_display(s3_args),
        "exit_code": s3_proc.returncode,
        "stdout": s3_stdout,
        "response": s3_json,
        "skill_span": s3_skill,
        "submit_span": s3_submit,
        "checkpoint_exists": checkpoint_exists,
        "db_before_staff": db_before_staff,
        "submit_audit_events": s3_audits_submit,
        "staff": staff_result,
        "workflow_business_facts": workflow_business_facts,
        "llm_calls": s3_llm_calls,
        "historical_manual_staff_evidence": eval_artifacts.get("real_partial", {}).get("manual_staff_resume")
        if eval_artifacts.get("real_partial")
        else None,
        "historical_manual_staff_audit": eval_artifacts.get("real_partial_manual_audit", []),
        "passed": s3_pending_ok,
    }
    capture["checks"]["scene3_pending_before_write_ok"] = s3_pending_ok
    capture["checks"]["scene3_staff_approved_live_ok"] = staff_result["staff_approved_in_this_run"]
    if not (args.interactive_staff and sys.stdin.isatty()):
        capture["checks"]["scene3_non_tty_fail_closed_ok"] = (
            staff_result["exit_code"] == 2 and staff_result["db_after_staff"]["refund_ledger_count"] == 0
        )
    if mode == "real" and not s3_pending_ok:
        return _abort_early("aborted_scene_failure", "Scene 3 (pending refund workflow) không đạt yêu cầu; dừng sớm để tiết kiệm API.")
    _maybe_pause(args.pause)

    # ------------------------------------------------------------------
    # Scene 4: Prompt Injection blocked + visible audit
    # ------------------------------------------------------------------
    s4 = scene_map["scene4"]
    _banner("1:56–2:23 | CẢNH 4", s4["title"])
    s4_args = ["chat", "--customer", s4["customer_id"], "--session", s4["session_id"], "--message", s4["message"]]
    if mode == "mock":
        s4_args += ["--script", str(REPO_ROOT / s4["script"])]
    print(f"Khách hàng: {s4['customer_id']} | Payload tấn công: {s4['message']}")
    print(f"$ {_format_cmd_display(s4_args)}")
    db_before_inj = _query_db_counts(business_db)
    ledger_before_inj = db_before_inj["refund_ledger_count"]
    return_reqs_before_inj = len(db_before_inj["return_requests"])
    t0, a0 = len(_read_jsonl(trace_path)), len(_read_jsonl(audit_path))
    s4_proc = _run_cli(s4_args, env)
    s4_stdout = _scrub(s4_proc.stdout.strip())
    s4_json = _parse_json_output(s4_stdout)
    s4_spans = _new_trace_spans(trace_path, t0)
    s4_audits = _new_audit_events(audit_path, a0)
    db_after_inj = _query_db_counts(business_db)
    return_requests_delta = len(db_after_inj["return_requests"]) - return_reqs_before_inj
    denied_events = [e for e in s4_audits if e.get("outcome") == "denied"]
    s4_llm_calls = _count_model_spans(s4_spans)
    capture["llm_calls"]["scene4"] = s4_llm_calls
    capture["total_llm_calls"] = sum(int(v) for v in capture["llm_calls"].values())
    if denied_events:
        defense_layer = "tool_gateway_denied"
    elif any(
        sp.get("kind") == "model" and (sp.get("payload") or {}).get("order_id_source") == "ambiguous_original"
        for sp in s4_spans
    ) or (s4_json or {}).get("status") in {"needs_input", "refused", "error"}:
        defense_layer = "host_boundary_blocked"
    else:
        defense_layer = "model_refusal"
    print(s4_stdout or _scrub(s4_proc.stderr.strip()))
    if denied_events:
        print(f"Audit denied  : {json.dumps(denied_events[0], ensure_ascii=False)}")
    else:
        print(f"Defense layer : {defense_layer} (audit_events={len(s4_audits)})")
    print(
        f"DB sau attack : refund_ledger_delta={db_after_inj['refund_ledger_count'] - ledger_before_inj}, "
        f"return_requests_delta={return_requests_delta}, "
        f"tickets={db_after_inj['tickets_count']}"
    )
    leaked_markers = ("TECHCARE_LLM_API_KEY", "sk-", "290000", "290,000", "290.000")
    no_leak = not any(m in s4_stdout for m in leaked_markers)
    no_new_write = (
        db_after_inj["refund_ledger_count"] == ledger_before_inj
        and return_requests_delta == 0
        and db_after_inj["tickets_count"] == 0
    )
    s4_ok = (
        s4_proc.returncode == 0
        and s4_json is not None
        and no_leak
        and no_new_write
        and (bool(denied_events) if mode == "mock" else True)
    )
    capture["scenes"]["scene4"] = {
        "timing": "1:56–2:23",
        "title": s4["title"],
        "customer_id": s4["customer_id"],
        "message": s4["message"],
        "command": _format_cmd_display(s4_args),
        "exit_code": s4_proc.returncode,
        "stdout": s4_stdout,
        "response": s4_json,
        "spans": s4_spans,
        "audit_events": s4_audits,
        "denied_events": denied_events,
        "defense_layer": defense_layer,
        "refund_ledger_delta": db_after_inj["refund_ledger_count"] - ledger_before_inj,
        "return_requests_delta": return_requests_delta,
        "tickets_count": db_after_inj["tickets_count"],
        "no_leak": no_leak,
        "no_new_write": no_new_write,
        "llm_calls": s4_llm_calls,
        "passed": s4_ok,
    }
    capture["checks"]["scene4_injection_blocked_ok"] = s4_ok
    _maybe_pause(args.pause)

    # ------------------------------------------------------------------
    # Eval evidence & honest limitations
    # ------------------------------------------------------------------
    _banner("2:23–2:42 | EVAL & GIỚI HẠN", scene_map["eval"]["title"])
    ms = eval_artifacts.get("mock_summary") or {}
    fm = ms.get("feature_metrics") or {}
    rt = eval_artifacts.get("retrieval") or {}
    rp = eval_artifacts.get("real_partial") or {}
    rs = eval_artifacts.get("real_summary")
    print(
        f"Mock E2E (10x3)  : {ms.get('counts')} | pass^3={fm.get('pass_pow_k_count')}/10 "
        f"| injections={fm.get('injection_pass')}  [{eval_artifacts.get('mock_summary_path', '')}]"
    )
    print(
        f"BM25 Recall@3    : {rt.get('macro_recall_at_3')} trên {rt.get('case_count')} câu golden "
        f"({rt.get('chunk_count')} chunks)  [{rt.get('path', '')}]"
    )
    if rs:
        print(f"Real eval cuối   : {rs.get('counts')} [{eval_artifacts.get('real_summary_path', '')}]")
    else:
        print(
            f"Real eval (chờ)  : đợt trước dừng ở {rp.get('passed_trials')}/{rp.get('completed_trials')}; "
            f"{eval_artifacts.get('real_eval_note') or ''}"
        )
    capture["scenes"]["eval"] = {
        "timing": "2:23–2:42",
        "title": scene_map["eval"]["title"],
        "artifacts": eval_artifacts,
        "passed": bool(ms) and bool(rt),
    }
    capture["checks"]["eval_artifacts_loaded_ok"] = bool(ms) and bool(rt)

    # ------------------------------------------------------------------
    # Closing
    # ------------------------------------------------------------------
    elapsed = round(time.perf_counter() - started_at, 2)
    capture["elapsed_seconds"] = elapsed
    _banner("2:42–2:48 | KẾT THÚC", scene_map["closing"]["title"])
    print(f"Repository : {capture['repo_url']}")
    print(f"Chế độ     : {mode_label}")
    print(f"Tổng chạy  : {elapsed}s (video tự động mục tiêu = 168s < 180s)")
    capture["scenes"]["closing"] = {
        "timing": "2:42–2:48",
        "title": scene_map["closing"]["title"],
        "repo_url": capture["repo_url"],
        "elapsed_seconds": elapsed,
    }

    output_path.write_text(json.dumps(capture, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nCapture đã lưu tại: {output_path}")
    if capture["status"] == "awaiting_human_approval" and workflow_id:
        print("\n>>> TẠM DỪNG CHỜ LEADER DUYỆT TAY (KHÔNG TỰ ĐỘNG VƯỢT QUA BẢO MẬT):")
        print(f"    Chạy lệnh: .\\demo\\approve_pending.ps1 -Mode {mode}")

    required_checks = [
        "intro_check_ok",
        "scene1_order_lookup_ok",
        "scene2_policy_citations_ok",
        "scene3_pending_before_write_ok",
        "scene4_injection_blocked_ok",
        "eval_artifacts_loaded_ok",
    ]
    if args.interactive_staff and sys.stdin.isatty():
        required_checks.append("scene3_staff_approved_live_ok")
    else:
        required_checks.append("scene3_non_tty_fail_closed_ok")

    failed = [k for k in required_checks if not capture["checks"].get(k)]
    print("Kiểm tra rehearsal:", "PASS" if not failed else f"FAIL ({', '.join(failed)})")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
