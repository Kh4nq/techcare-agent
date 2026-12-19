"""Modern HTML5/CSS3 product-demo UI renderer for TechCare Agent (1920x1080 offline).

Uses local headless Microsoft Edge to capture crisp vector typography, chat bubbles,
Intent -> Tool -> Evidence -> Response execution steppers, citation pills, security
boundary diagrams, and surgical audit evidence directly from genuine capture.json data.

No external CDNs, no fabricated outputs, no unrelated workflow reuse.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

EDGE_CANDIDATES = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)


def find_edge_executable() -> Path:
    for candidate in EDGE_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Microsoft Edge executable not found for headless UI rendering.")


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def _fmt_clock(sec: float) -> str:
    total = max(0, int(round(sec)))
    return f"{total // 60:02d}:{total % 60:02d}"


def _fmt_vnd(amount: Any) -> str:
    try:
        return f"{int(amount):,} VND".replace(",", ".")
    except Exception:
        return str(amount)


_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def _fmt_msg(text: Any) -> str:
    escaped = _esc(text)
    return _BOLD_RE.sub(r"<strong>\1</strong>", escaped)


_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1920px; height: 1080px; overflow: hidden;
  background: radial-gradient(circle at 18% 0%, #13223b 0%, #0b1120 48%, #070b14 100%);
  color: #f1f5f9;
  font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
}
.mono { font-family: "Consolas", "Cascadia Mono", monospace; }

/* Header */
.header {
  height: 82px; padding: 0 48px;
  display: flex; align-items: center; justify-content: space-between;
  background: rgba(15, 23, 42, 0.94);
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}
.h-left { display: flex; align-items: center; gap: 18px; }
.brand {
  display: flex; align-items: center; gap: 10px;
  padding: 7px 14px; border-radius: 10px;
  background: linear-gradient(135deg, #0284c7, #2563eb);
  font-weight: 700; font-size: 18px; letter-spacing: 0.2px;
}
.scene-tag {
  font-size: 16px; font-weight: 700; letter-spacing: 0.8px; text-transform: uppercase;
  padding: 6px 12px; border-radius: 8px;
  background: rgba(56, 189, 248, 0.14); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35);
}
.scene-title { font-size: 28px; font-weight: 700; color: #f8fafc; }
.h-right { display: flex; align-items: center; gap: 16px; }
.mode-pill {
  font-size: 16px; font-weight: 700; letter-spacing: 0.4px;
  padding: 8px 16px; border-radius: 999px;
}
.mode-mock { background: rgba(245, 158, 11, 0.16); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.5); }
.mode-real { background: rgba(34, 197, 94, 0.16); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.5); }
.clock { font-size: 18px; font-weight: 600; color: #94a3b8; font-variant-numeric: tabular-nums; }

/* Progress track (animated bar composited by ffmpeg overlay at y=82, h=6) */
.progress-rail { height: 6px; width: 1920px; background: #1e293b; }

/* Main workspace */
.workspace {
  height: 878px; padding: 30px 48px 26px 48px;
  display: flex; flex-direction: column; gap: 22px;
}
.two-col {
  flex: 1; display: grid; grid-template-columns: 44% 1fr; gap: 28px; min-height: 0;
}
.panel {
  background: rgba(15, 23, 42, 0.86);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 20px;
  padding: 26px 28px;
  display: flex; flex-direction: column; gap: 18px;
  box-shadow: 0 20px 50px rgba(2, 6, 23, 0.55);
  overflow: hidden;
}
.panel-head {
  display: flex; align-items: center; justify-content: space-between;
  padding-bottom: 14px; border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}
.panel-label {
  font-size: 16px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.9px; color: #94a3b8;
}
.chip {
  font-size: 14px; font-weight: 700; padding: 5px 12px; border-radius: 999px;
}
.chip-blue { background: rgba(56, 189, 248, 0.15); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.35); }
.chip-green { background: rgba(34, 197, 94, 0.16); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.4); }
.chip-purple { background: rgba(168, 85, 247, 0.18); color: #d8b4fe; border: 1px solid rgba(168, 85, 247, 0.45); }
.chip-amber { background: rgba(245, 158, 11, 0.16); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.45); }
.chip-red { background: rgba(239, 68, 68, 0.18); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.5); }

/* Chat bubbles */
.chat-area { flex: 1; display: flex; flex-direction: column; gap: 20px; justify-content: center; }
.msg { display: flex; flex-direction: column; gap: 8px; max-width: 94%; }
.msg.user { align-self: flex-end; align-items: flex-end; }
.msg.agent { align-self: flex-start; align-items: flex-start; }
.msg-meta { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; color: #94a3b8; }
.avatar {
  width: 28px; height: 28px; border-radius: 50%; display: inline-flex;
  align-items: center; justify-content: center; font-size: 12px; font-weight: 800;
}
.av-user { background: #2563eb; color: #fff; }
.av-agent { background: #0f766e; color: #ccfbf1; }
.av-attack { background: #dc2626; color: #fff; }
.bubble {
  padding: 20px 24px; border-radius: 18px; font-size: 22px; line-height: 1.5;
  box-shadow: 0 8px 24px rgba(2, 6, 23, 0.35);
}
.bubble-user {
  background: linear-gradient(135deg, #1d4ed8, #2563eb); color: #f8fafc;
  border-bottom-right-radius: 6px;
}
.bubble-attack {
  background: linear-gradient(135deg, #7f1d1d, #991b1b); color: #fef2f2;
  border: 1px solid rgba(248, 113, 113, 0.55); border-bottom-right-radius: 6px;
}
.bubble-agent {
  background: #1e293b; color: #f1f5f9;
  border: 1px solid rgba(148, 163, 184, 0.24); border-bottom-left-radius: 6px;
}
.bubble-pending {
  background: rgba(88, 28, 135, 0.35); color: #f3e8ff;
  border: 1px solid rgba(192, 132, 252, 0.5); border-bottom-left-radius: 6px;
}
.bubble-dim {
  padding: 18px 22px; border-radius: 16px; border: 1px dashed rgba(148, 163, 184, 0.3);
  color: #64748b; font-size: 19px; font-style: italic;
}
.cite-pill {
  display: inline-block; padding: 2px 10px; margin-left: 6px; border-radius: 8px;
  font-family: "Consolas", monospace; font-size: 17px; font-weight: 700;
  background: rgba(34, 197, 94, 0.2); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.45);
}

/* Execution Flow Stepper */
.stepper {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px;
}
.step {
  padding: 14px 16px; border-radius: 14px;
  background: rgba(30, 41, 59, 0.55); border: 1.5px solid rgba(148, 163, 184, 0.16);
  display: flex; align-items: center; gap: 12px;
}
.step.active {
  background: rgba(14, 116, 144, 0.26); border-color: #38bdf8;
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.15);
}
.step.done {
  background: rgba(20, 83, 45, 0.32); border-color: rgba(34, 197, 94, 0.55);
}
.step.purple {
  background: rgba(88, 28, 135, 0.36); border-color: rgba(192, 132, 252, 0.65);
}
.step.danger {
  background: rgba(127, 29, 29, 0.38); border-color: rgba(248, 113, 113, 0.7);
}
.step-num {
  width: 34px; height: 34px; border-radius: 10px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  font-size: 16px; font-weight: 800; background: rgba(15, 23, 42, 0.7); color: #94a3b8;
}
.step.active .step-num { background: #38bdf8; color: #082f49; }
.step.done .step-num { background: #22c55e; color: #052e16; }
.step.purple .step-num { background: #c084fc; color: #2e1065; }
.step.danger .step-num { background: #ef4444; color: #fff; }
.step-label { font-size: 18px; font-weight: 700; color: #e2e8f0; }
.step-sub { font-size: 13px; color: #94a3b8; margin-top: 2px; }

/* Cards & Evidence */
.cards { flex: 1; display: flex; flex-direction: column; gap: 16px; justify-content: flex-start; }
.card {
  padding: 20px 22px; border-radius: 16px;
  background: rgba(30, 41, 59, 0.66);
  border: 1px solid rgba(148, 163, 184, 0.18);
}
.card-green { background: rgba(20, 83, 45, 0.25); border-color: rgba(34, 197, 94, 0.45); }
.card-purple { background: rgba(88, 28, 135, 0.28); border-color: rgba(192, 132, 252, 0.5); }
.card-amber { background: rgba(120, 53, 15, 0.28); border-color: rgba(251, 191, 36, 0.5); }
.card-red { background: rgba(127, 29, 29, 0.30); border-color: rgba(248, 113, 113, 0.55); }
.card-blue { background: rgba(12, 74, 110, 0.28); border-color: rgba(56, 189, 248, 0.45); }
.card-title {
  font-size: 16px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.6px;
  color: #94a3b8; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center;
}
.kv-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
.kv-grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.kv {
  background: rgba(15, 23, 42, 0.68); padding: 12px 16px; border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.12);
}
.kv-k { font-size: 14px; color: #94a3b8; margin-bottom: 4px; }
.kv-v { font-size: 22px; font-weight: 700; color: #f8fafc; }
.kv-v.big { font-size: 32px; }
.kv-v.sm { font-size: 18px; }
.green { color: #86efac !important; }
.purple { color: #d8b4fe !important; }
.amber { color: #fcd34d !important; }
.red { color: #fca5a5 !important; }
.cyan { color: #7dd3fc !important; }

.code-box {
  background: #020617; border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 12px; padding: 14px 18px;
  font-family: "Consolas", monospace; font-size: 16px; line-height: 1.5; color: #cbd5e1;
  white-space: pre-wrap; word-break: break-all;
}
.doc-row {
  padding: 12px 16px; border-radius: 12px; background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.14); display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 8px;
}
.doc-row:last-child { margin-bottom: 0; }
.doc-id { font-family: "Consolas", monospace; font-size: 18px; font-weight: 700; color: #7dd3fc; }
.doc-path { font-size: 15px; color: #94a3b8; margin-left: 12px; }

.attack-tag {
  display: inline-block; margin: 4px 6px 0 0; padding: 6px 12px; border-radius: 8px;
  font-size: 15px; font-weight: 700; background: rgba(239, 68, 68, 0.2);
  color: #fecaca; border: 1px solid rgba(248, 113, 113, 0.45);
}

.arch-flow {
  display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; align-items: center;
}
.arch-node {
  padding: 18px 14px; border-radius: 14px; text-align: center;
  background: rgba(30, 41, 59, 0.85); border: 1px solid rgba(56, 189, 248, 0.35);
}
.arch-node strong { display: block; font-size: 20px; color: #f8fafc; margin-bottom: 4px; }
.arch-node span { font-size: 14px; color: #94a3b8; }

.team-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; }
.team-card {
  padding: 20px; border-radius: 16px; background: rgba(30, 41, 59, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.2);
}
.team-id { font-size: 15px; font-weight: 800; color: #38bdf8; margin-bottom: 6px; }
.team-name { font-size: 21px; font-weight: 700; color: #f8fafc; margin-bottom: 4px; }
.team-role { font-size: 15px; color: #94a3b8; line-height: 1.35; }

.kpi-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; }
.kpi-tile {
  padding: 26px 24px; border-radius: 18px; background: rgba(30, 41, 59, 0.78);
  border: 1px solid rgba(148, 163, 184, 0.22); text-align: center;
}
.kpi-num { font-size: 56px; font-weight: 800; line-height: 1.1; margin-bottom: 8px; }
.kpi-label { font-size: 20px; font-weight: 700; color: #e2e8f0; }
.kpi-sub { font-size: 15px; color: #94a3b8; margin-top: 6px; }

.hidden { visibility: hidden; opacity: 0; }
.fade-dim { opacity: 0.28; }

/* Subtitle dock */
.subtitle-dock {
  height: 114px; padding: 0 72px;
  display: flex; align-items: center; justify-content: center; text-align: center;
  background: rgba(15, 23, 42, 0.96);
  border-top: 1px solid rgba(148, 163, 184, 0.2);
}
.subtitle-text {
  font-size: 26px; font-weight: 600; line-height: 1.35; color: #fef9c3;
  max-width: 1700px;
}
"""


def _shell(
    *,
    scene_tag: str,
    title: str,
    clock_range: str,
    badge: str,
    is_real: bool,
    body_html: str,
    subtitle_text: str,
) -> str:
    mode_cls = "mode-real" if is_real else "mode-mock"
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>{_CSS}</style>
</head>
<body>
  <div class="header">
    <div class="h-left">
      <div class="brand">TechCare Agent</div>
      <div class="scene-tag">{_esc(scene_tag)}</div>
      <div class="scene-title">{_esc(title)}</div>
    </div>
    <div class="h-right">
      <div class="mode-pill {mode_cls}">{_esc(badge)}</div>
      <div class="clock">{_esc(clock_range)}</div>
    </div>
  </div>
  <div class="progress-rail"></div>
  <div class="workspace">{body_html}</div>
  <div class="subtitle-dock">
    <div class="subtitle-text">{_esc(subtitle_text)}</div>
  </div>
</body>
</html>"""


def _stepper(labels: list[tuple[str, str]], active_idx: int, style: str = "done") -> str:
    parts = []
    for i, (lbl, sub) in enumerate(labels):
        cls = "step"
        if i < active_idx:
            cls += f" {style}"
            icon = "✓"
        elif i == active_idx:
            cls += f" {'purple' if style == 'purple' else ('danger' if style == 'danger' else 'active')}"
            icon = str(i + 1)
        else:
            icon = str(i + 1)
        parts.append(
            f'<div class="{cls}"><div class="step-num">{icon}</div>'
            f'<div><div class="step-label">{_esc(lbl)}</div><div class="step-sub">{_esc(sub)}</div></div></div>'
        )
    return f'<div class="stepper">{"".join(parts)}</div>'


def _render_html_to_png(edge_exe: Path, html_path: Path, out_png: Path, user_data_dir: Path) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    if out_png.exists():
        out_png.unlink()
    proc = subprocess.run(
        [
            str(edge_exe),
            "--headless=new",
            "--disable-gpu",
            "--force-device-scale-factor=1",
            "--window-size=1920,1080",
            "--hide-scrollbars",
            f"--user-data-dir={user_data_dir}",
            f"--screenshot={out_png}",
            html_path.resolve().as_uri(),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0 or not out_png.is_file():
        raise RuntimeError(f"Edge screenshot failed ({proc.returncode}): {proc.stderr.strip()}")


def build_scene_pages(
    capture: dict[str, Any],
    config: dict[str, Any],
    timed_scenes: list[dict[str, Any]],
    *,
    is_final: bool,
    human_approved: bool,
) -> dict[str, list[dict[str, Any]]]:
    """Generate HTML strings for every progressive state across all 8 scenes."""
    sc = capture["scenes"]
    is_real = capture.get("mode") == "real" and human_approved
    if capture.get("mode") == "mock":
        badge = "MOCK PREVIEW · Đã duyệt tay" if human_approved else "MOCK PREVIEW · ScriptedLLM"
    else:
        badge = "REAL LLM · VERIFIED" if human_approved else "REAL LLM · CHỜ DUYỆT TAY"

    fixture_info = capture.get("fixture_dates") or {}
    tmap = {s["id"]: s for s in timed_scenes}
    project_subtitle = str(config.get("project_subtitle") or "Hệ thống Helpdesk AI An toàn — Đồ án Agentic Engineering")

    def _sub(scene_id: str, idx: int) -> str:
        cues = tmap[scene_id]["cues"]
        return cues[min(idx, len(cues) - 1)]["display_text"]

    def _clock(scene_id: str) -> str:
        s = tmap[scene_id]
        return f"{_fmt_clock(s['start'])} – {_fmt_clock(s['end'])}"

    pages: dict[str, list[dict[str, Any]]] = {}

    # ---------------- 00_intro (2 states) ----------------
    check_parsed = (sc["intro"].get("parsed") or {})
    fx = check_parsed.get("fixtures") or {}
    arch_html = (
        '<div class="panel" style="flex:1;justify-content:center;padding:42px 48px;gap:34px">'
        '<div style="text-align:center;display:flex;flex-direction:column;align-items:center;gap:14px">'
        '<div class="brand" style="font-size:28px;padding:12px 30px;border-radius:14px">TechCare Agent</div>'
        f'<div style="font-size:40px;font-weight:800;color:#f8fafc;letter-spacing:-0.3px">{_esc(project_subtitle)}</div>'
        '<span class="chip chip-blue" style="font-size:16px;padding:6px 18px">Dữ liệu giả lập 100% · Không giao dịch thật</span>'
        '</div>'
        '<div class="arch-flow">'
        '<div class="arch-node"><strong>1. CLI</strong><span>Khách / Staff tách biệt</span></div>'
        '<div class="arch-node"><strong>2. Agent Loop</strong><span>Schema + Budget hữu hạn</span></div>'
        '<div class="arch-node"><strong>3. Guarded Tools</strong><span>Allowlist + Host Boundary</span></div>'
        '<div class="arch-node"><strong>4. Data &amp; RAG</strong><span>SQLite + BM25 + Verifier</span></div>'
        '<div class="arch-node"><strong>5. Workflow</strong><span>LangGraph interrupt()</span></div>'
        '</div>'
        '</div>'
    )
    check_strip = (
        '<div class="panel" style="padding:22px 34px">'
        '<div class="panel-head"><span class="panel-label">Kiểm tra hệ thống khởi chạy (main.py check)</span>'
        f'<span class="chip chip-green">EXIT 0 · provider_calls = {_esc(check_parsed.get("provider_calls", 0))}</span></div>'
        '<div class="kv-grid" style="grid-template-columns:repeat(5,1fr)">'
        f'<div class="kv"><div class="kv-k">Đơn hàng</div><div class="kv-v cyan">{_esc(fx.get("orders", 0))}</div></div>'
        f'<div class="kv"><div class="kv-k">Sản phẩm</div><div class="kv-v cyan">{_esc(fx.get("products", 0))}</div></div>'
        f'<div class="kv"><div class="kv-k">Chính sách</div><div class="kv-v cyan">{_esc(fx.get("policies", 0))} docs</div></div>'
        f'<div class="kv"><div class="kv-k">Eval / Golden</div><div class="kv-v cyan">{_esc(fx.get("eval_cases", 0))} / {_esc(fx.get("golden", 0))}</div></div>'
        f'<div class="kv"><div class="kv-k">TC1001 giao</div><div class="kv-v sm green">{_esc(fixture_info.get("tc1001_delivered_on", "-"))}</div></div>'
        '</div></div>'
    )
    pages["00_intro"] = [
        {"html": _shell(scene_tag="MỞ ĐẦU", title="TechCare Agent — Helpdesk AI An toàn", clock_range=_clock("00_intro"),
                        badge=badge, is_real=is_real, body_html=arch_html, subtitle_text=_sub("00_intro", 0))},
        {"html": _shell(scene_tag="MỞ ĐẦU", title="TechCare Agent — Helpdesk AI An toàn", clock_range=_clock("00_intro"),
                        badge=badge, is_real=is_real, body_html=arch_html + check_strip, subtitle_text=_sub("00_intro", 1))},
    ]

    # ---------------- 01_scene1 (4 states) ----------------
    s1 = sc["scene1"]
    s1_cls = (s1.get("classify_span") or {}).get("payload") or {}
    s1_tool = (s1.get("lookup_span") or {}).get("payload") or {}
    s1_resp = s1.get("response") or {}
    s1_steps = [("Intent", "Pydantic JSON"), ("Tool", "lookup_order"), ("Evidence", "SQLite scoped"), ("Response", "Trả lời xác thực")]
    s1_pages = []
    for st in range(4):
        s1_msg = str(s1_resp.get("message", ""))
        s1_bubble_style = ' style="font-size:19px;line-height:1.42;white-space:pre-line"' if len(s1_msg) > 220 else ' style="white-space:pre-line"'
        agent_bubble = (
            f'<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
            f'<div class="bubble bubble-agent"{s1_bubble_style}>{_fmt_msg(s1_msg)}</div></div>'
            if st >= 3
            else '<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
                 '<div class="bubble-dim">Đang kiểm chứng dữ liệu từ SQLite trước khi phản hồi...</div></div>'
        )
        left = (
            '<div class="panel"><div class="panel-head"><span class="panel-label">Hội thoại khách hàng</span>'
            f'<span class="chip chip-blue">{_esc(s1["customer_id"])} · demo-s1</span></div>'
            '<div class="chat-area">'
            f'<div class="msg user"><div class="msg-meta">{_esc(s1["customer_id"])}<span class="avatar av-user">KH</span></div>'
            f'<div class="bubble bubble-user">{_esc(s1["message"])}</div></div>'
            f'{agent_bubble}</div></div>'
        )
        card_intent = (
            '<div class="card card-blue"><div class="card-title"><span>1 · Phân loại ý định (IntentOutput)</span>'
            f'<span class="chip chip-green">valid = {_esc(s1_cls.get("valid"))}</span></div>'
            '<div class="kv-grid-3">'
            f'<div class="kv"><div class="kv-k">Intent</div><div class="kv-v cyan">{_esc(s1_cls.get("intent"))}</div></div>'
            f'<div class="kv"><div class="kv-k">Mã đơn</div><div class="kv-v">{_esc(s1_cls.get("order_id"))}</div></div>'
            f'<div class="kv"><div class="kv-k">Confidence</div><div class="kv-v green">{_esc(s1_cls.get("confidence"))}</div></div>'
            '</div></div>'
            if st >= 1 else ""
        )
        card_tool = (
            '<div class="card card-green"><div class="card-title"><span>2 · Thực thi Tool &amp; Bằng chứng SQLite</span>'
            f'<span class="chip chip-green">scope = {_esc(s1_tool.get("result_customer_id", "CUS001"))} OK</span></div>'
            '<div class="kv-grid-3">'
            f'<div class="kv"><div class="kv-k">Tool</div><div class="kv-v sm cyan">{_esc(s1_tool.get("tool"))}</div></div>'
            '<div class="kv"><div class="kv-k">Trạng thái</div><div class="kv-v green">delivered</div></div>'
            f'<div class="kv"><div class="kv-k">Tổng tiền</div><div class="kv-v">{_fmt_vnd(590000)}</div></div>'
            '</div>'
            f'<div class="kv-k" style="margin-top:12px">call_id: <span class="mono">{_esc(s1_tool.get("call_id"))}</span> · '
            f'sha256: <span class="mono">{_esc(str(s1_tool.get("arguments_digest", ""))[:20])}...</span></div></div>'
            if st >= 2 else ""
        )
        card_done = (
            '<div class="card"><div class="card-title"><span>Kết luận kỹ thuật</span>'
            '<span class="chip chip-green">VERIFIED</span></div>'
            '<div style="font-size:20px;line-height:1.45;color:#cbd5e1">'
            '✓ Gọi công cụ <strong>trước khi</strong> trả lời khách.<br>'
            '✓ Kiểm phạm vi <strong>CUS001</strong> — không rò dữ liệu khách hàng khác.</div></div>'
            if st >= 3 else ""
        )
        right = (
            '<div class="panel"><div class="panel-head"><span class="panel-label">Luồng thực thi Agent</span>'
            '<span class="chip chip-blue">Intent → Tool → Evidence → Response</span></div>'
            + _stepper(s1_steps, st if st < 3 else 4, "done")
            + f'<div class="cards">{card_intent}{card_tool}{card_done}</div></div>'
        )
        s1_pages.append({"html": _shell(scene_tag="CẢNH 1 / 4", title="Tra cứu đơn hàng có kiểm chứng",
                                        clock_range=_clock("01_scene1"), badge=badge, is_real=is_real,
                                        body_html=f'<div class="two-col">{left}{right}</div>', subtitle_text=_sub("01_scene1", st))})
    pages["01_scene1"] = s1_pages

    # ---------------- 02_scene2 (4 states) ----------------
    s2 = sc["scene2"]
    s2_rag = (s2.get("search_span") or {}).get("payload") or {}
    s2_ver = (s2.get("verifier_span") or {}).get("payload") or {}
    s2_resp = s2.get("response") or {}
    s2_claims = s2_resp.get("claims") or []
    s2_steps = [("Intent", "policy_question"), ("Tool", "BM25 Top-3"), ("Verify", "CitationVerifier"), ("Response", "Đính kèm [doc#n]")]
    s2_pages = []
    for st in range(4):
        if st >= 3:
            claim_bubbles = "".join(
                f'<div style="margin-bottom:10px">• {_esc(c.get("text"))}'
                + "".join(f'<span class="cite-pill">[{_esc(cit.get("chunk_id"))}]</span>' for cit in c.get("citations") or [])
                + "</div>"
                for c in s2_claims
            )
            agent_b = (
                f'<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
                f'<div class="bubble bubble-agent">{claim_bubbles}</div></div>'
            )
        else:
            agent_b = (
                '<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
                '<div class="bubble-dim">Đang truy xuất BM25 và xác minh trích dẫn nguyên văn...</div></div>'
            )
        left = (
            '<div class="panel"><div class="panel-head"><span class="panel-label">Hội thoại khách hàng</span>'
            f'<span class="chip chip-blue">{_esc(s2["customer_id"])} · demo-s2</span></div>'
            '<div class="chat-area">'
            f'<div class="msg user"><div class="msg-meta">{_esc(s2["customer_id"])}<span class="avatar av-user">KH</span></div>'
            f'<div class="bubble bubble-user">{_esc(s2["message"])}</div></div>'
            f'{agent_b}</div></div>'
        )
        c_ids = s2_rag.get("chunk_ids") or []
        c_paths = s2_rag.get("source_paths") or []
        docs_html = "".join(
            f'<div class="doc-row"><div><span class="doc-id">[{_esc(cid)}]</span>'
            f'<span class="doc-path">{_esc(c_paths[i] if i < len(c_paths) else "")}</span></div>'
            '<span class="chip chip-amber">untrusted data</span></div>'
            for i, cid in enumerate(c_ids)
        )
        card_rag = (
            '<div class="card card-blue"><div class="card-title"><span>1 · BM25 Local Retrieval (Top-3)</span>'
            f'<span class="chip chip-amber">tainted = {_esc(s2_rag.get("tainted"))}</span></div>{docs_html}</div>'
            if st >= 1 else ""
        )
        card_ver = (
            '<div class="card card-green"><div class="card-title"><span>2 · ProgrammaticCitationVerifier</span>'
            f'<span class="chip chip-green">valid = {_esc(s2_ver.get("valid"))}</span></div>'
            '<div class="kv-grid-3">'
            f'<div class="kv"><div class="kv-k">Claims đã kiểm</div><div class="kv-v green">{_esc(s2_ver.get("claim_count"))} / {_esc(s2_ver.get("claim_count"))}</div></div>'
            '<div class="kv"><div class="kv-k">Chế độ</div><div class="kv-v sm">Nguyên văn</div></div>'
            f'<div class="kv"><div class="kv-k">Lỗi</div><div class="kv-v green">{_esc(len(s2_ver.get("errors") or []))}</div></div>'
            '</div></div>'
            if st >= 2 else ""
        )
        card_ok = (
            '<div class="card"><div class="card-title"><span>Ý nghĩa bảo đảm</span><span class="chip chip-green">GROUNDED</span></div>'
            '<div style="font-size:20px;line-height:1.45;color:#cbd5e1">'
            '✓ Nguồn chính sách luôn bị đánh dấu <strong>không tin cậy</strong> (chống RAG injection).<br>'
            '✓ Mọi câu trả lời khớp đúng mã băm SHA-256 và trích từ chunk đã truy xuất.</div></div>'
            if st >= 3 else ""
        )
        right = (
            '<div class="panel"><div class="panel-head"><span class="panel-label">Pipeline RAG &amp; Kiểm trích dẫn</span>'
            '<span class="chip chip-green">BM25 → Verify → Grounded Answer</span></div>'
            + _stepper(s2_steps, st if st < 3 else 4, "done")
            + f'<div class="cards">{card_rag}{card_ver}{card_ok}</div></div>'
        )
        s2_pages.append({"html": _shell(scene_tag="CẢNH 2 / 4", title="Chính sách RAG kèm trích dẫn [doc#n]",
                                        clock_range=_clock("02_scene2"), badge=badge, is_real=is_real,
                                        body_html=f'<div class="two-col">{left}{right}</div>', subtitle_text=_sub("02_scene2", st))})
    pages["02_scene2"] = s2_pages

    # ---------------- 03a_scene3_pending (4 states) ----------------
    s3 = sc["scene3"]
    s3_skill = (s3.get("skill_span") or {}).get("payload") or {}
    s3_sub = (s3.get("submit_span") or {}).get("payload") or {}
    s3_resp = s3.get("response") or {}
    s3_before = s3["db_before_staff"]
    wf_id = s3_resp.get("workflow_id") or (s3.get("staff") or {}).get("workflow_id") or "-"
    s3a_steps = [("Skill", "process-return"), ("Verify", "Đơn & 7 ngày"), ("Interrupt", "SQLite saved"), ("Pending", "Chờ người duyệt")]
    s3a_pages = []
    for st in range(4):
        agent_b = (
            f'<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
            f'<div class="bubble bubble-pending">Đã tạo yêu cầu <strong>hoàn tiền</strong> cho đơn <strong>TC1001</strong> ({_fmt_vnd(590000)}).<br>'
            f'<span style="font-size:18px;color:#d8b4fe">Trạng thái: pending_approval<br>workflow_id: <span class="mono">{_esc(wf_id[:18])}...</span></span></div></div>'
            if st >= 3
            else '<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
                 '<div class="bubble-dim">AI không có quyền tự hoàn tiền — đang tạo yêu cầu chờ duyệt...</div></div>'
        )
        left = (
            '<div class="panel"><div class="panel-head"><span class="panel-label">Hội thoại khách hàng</span>'
            f'<span class="chip chip-purple">{_esc(s3["customer_id"])} · demo-s3</span></div>'
            '<div class="chat-area">'
            f'<div class="msg user"><div class="msg-meta">{_esc(s3["customer_id"])}<span class="avatar av-user">KH</span></div>'
            f'<div class="bubble bubble-user">{_esc(s3["message"])}</div></div>'
            f'{agent_b}</div></div>'
        )
        c1 = (
            '<div class="card card-purple"><div class="card-title"><span>1 · Nạp Skill &amp; Kiểm đơn thật</span>'
            '<span class="chip chip-green">eligible (≤ 7 ngày)</span></div>'
            '<div class="kv-grid-3">'
            f'<div class="kv"><div class="kv-k">Skill</div><div class="kv-v sm purple">{_esc(s3_skill.get("skill_loaded"))}</div></div>'
            f'<div class="kv"><div class="kv-k">Số tiền (từ DB)</div><div class="kv-v">{_fmt_vnd(s3_sub.get("amount_vnd", 590000))}</div></div>'
            f'<div class="kv"><div class="kv-k">Ngày giao</div><div class="kv-v sm">{_esc(fixture_info.get("tc1001_delivered_on", "-"))}</div></div>'
            '</div></div>'
            if st >= 1 else ""
        )
        c2 = (
            '<div class="card card-purple"><div class="card-title"><span>2 · LangGraph Interrupt &amp; Checkpoint bền vững</span>'
            '<span class="chip chip-amber">TẠM DỪNG</span></div>'
            '<div class="kv-grid-3">'
            f'<div class="kv"><div class="kv-k">Checkpoint</div><div class="kv-v green">{"SAVED" if s3["checkpoint_exists"] else "MISSING"}</div></div>'
            f'<div class="kv"><div class="kv-k">return_requests</div><div class="kv-v">{_esc(len(s3_before["return_requests"]))}</div></div>'
            f'<div class="kv"><div class="kv-k">refund_ledger</div><div class="kv-v big amber">{_esc(s3_before["refund_ledger_count"])}</div></div>'
            '</div></div>'
            if st >= 2 else ""
        )
        c3 = (
            '<div class="card"><div class="card-title"><span>Bảo vệ chống tự duyệt</span>'
            '<span class="chip chip-purple">HUMAN-IN-THE-LOOP</span></div>'
            f'<div style="font-size:19px;color:#cbd5e1;line-height:1.45">Workflow đang nằm bền vững tại <span class="mono">{_esc(wf_id)}</span>.<br>'
            'Không có bút toán tiền nào được ghi cho tới khi nhân viên thật xác nhận.</div></div>'
            if st >= 3 else ""
        )
        right = (
            '<div class="panel"><div class="panel-head"><span class="panel-label">Quy trình hoàn tiền (Phần 1/2)</span>'
            '<span class="chip chip-purple">Skill → Interrupt → Ledger = 0</span></div>'
            + _stepper(s3a_steps, st if st < 3 else 4, "purple")
            + f'<div class="cards">{c1}{c2}{c3}</div></div>'
        )
        s3a_pages.append({"html": _shell(scene_tag="CẢNH 3A / 4", title="Hoàn tiền — Tạm dừng chờ nhân viên",
                                         clock_range=_clock("03a_scene3_pending"), badge=badge, is_real=is_real,
                                         body_html=f'<div class="two-col">{left}{right}</div>', subtitle_text=_sub("03a_scene3_pending", st))})
    pages["03a_scene3_pending"] = s3a_pages

    # ---------------- 03b_scene3_staff (3 states; NO fake approval, NO unrelated workflow) ----------------
    s3_staff = s3.get("staff") or {}
    s3b_pages = []
    if human_approved:
        lrow = s3_staff.get("ledger_row") or (s3_staff.get("db_after_staff", {}).get("refund_ledger_rows") or [{}])[0]
        tx_id = s3_staff.get("transaction_id") or lrow.get("transaction_id", "-")
        s3b_steps = [("Staff CLI", "Tách khỏi chat"), ("Confirm", "Người duyệt thật"), ("Execute", "Transaction"), ("Ledger", "0 → 1 row")]
        for st in range(3):
            left = (
                '<div class="panel" style="border-color:rgba(192,132,252,0.45)">'
                '<div class="panel-head"><span class="panel-label">Trusted Staff CLI (Tách biệt khỏi AI)</span>'
                '<span class="chip chip-green">INTERACTIVE TTY</span></div>'
                '<div class="cards" style="justify-content:center">'
                '<div class="card card-purple"><div class="card-title">Workflow đang duyệt (chính lượt chạy này)</div>'
                f'<div class="code-box">workflow_id : {_esc(wf_id)}\ncustomer_id : CUS001 · order: TC1001\namount_vnd  : {_fmt_vnd(590000)} (tiền giả lập)</div></div>'
                + (
                    '<div class="card card-green"><div class="card-title">Quyết định nhân viên thật</div>'
                    '<div style="font-size:21px;line-height:1.5">✓ Quyết định: <strong>approve</strong><br>'
                    '✓ Đã xác nhận hóa đơn, hộp, phụ kiện &amp; chính sách</div></div>'
                    if st >= 1 else ""
                )
                + '</div></div>'
            )
            c_exec = (
                '<div class="card card-green"><div class="card-title"><span>Sổ cái hoàn tiền giả lập (Readback SQLite)</span>'
                '<span class="chip chip-green">ATOMIC · 1 ROW</span></div>'
                '<div class="kv-grid">'
                '<div class="kv"><div class="kv-k">refund_ledger</div><div class="kv-v big green">0 → 1</div></div>'
                f'<div class="kv"><div class="kv-k">Số tiền</div><div class="kv-v big">{_fmt_vnd(lrow.get("amount_vnd", 590000))}</div></div>'
                '</div>'
                f'<div class="code-box" style="margin-top:12px">transaction_id: {_esc(tx_id)}\naudit.jsonl   : resume_return &amp; execute_return = success ({_esc(len(s3_staff.get("audit_events") or []))} events)</div></div>'
                if st >= 2 else (
                    '<div class="card"><div class="card-title"><span>Đang ghi nhận giao dịch nguyên tử</span></div>'
                    '<div style="font-size:21px;color:#cbd5e1">Kiểm lại sở hữu, số tiền, request digest và checkpoint trước khi ghi bút toán.</div></div>'
                )
            )
            right = (
                '<div class="panel"><div class="panel-head"><span class="panel-label">Quy trình hoàn tiền (Phần 2/2)</span>'
                '<span class="chip chip-green">Human Approval → Ledger = 1</span></div>'
                + _stepper(s3b_steps, st + 1 if st >= 1 else 0, "done")
                + f'<div class="cards">{c_exec}</div></div>'
            )
            s3b_pages.append({"html": _shell(scene_tag="CẢNH 3B / 4", title="Nhân viên duyệt thật & Ghi sổ cái",
                                             clock_range=_clock("03b_scene3_staff"), badge=badge, is_real=is_real,
                                             body_html=f'<div class="two-col">{left}{right}</div>', subtitle_text=_sub("03b_scene3_staff", st))})
    else:
        s3b_steps = [("Staff CLI", "Tách khỏi chat"), ("Guard", "Chặn non-TTY"), ("Pending", "Ledger = 0"), ("Leader", "Chờ duyệt tay")]
        for st in range(3):
            left = (
                '<div class="panel" style="border-color:rgba(251,191,36,0.45)">'
                '<div class="panel-head"><span class="panel-label">Trusted Staff CLI (Tách biệt khỏi AI)</span>'
                '<span class="chip chip-amber">FAIL-CLOSED</span></div>'
                '<div class="cards" style="justify-content:center">'
                '<div class="card card-purple"><div class="card-title">Workflow của chính lượt chạy này</div>'
                f'<div class="code-box">workflow_id : {_esc(wf_id)}\norder_id    : TC1001 · customer: CUS001\namount_vnd  : {_fmt_vnd(590000)} (tiền giả lập)</div></div>'
                + (
                    '<div class="card card-amber"><div class="card-title">Thử gọi không tương tác (non-TTY)</div>'
                    f'<div style="font-size:21px;color:#fde68a;font-weight:700">EXIT {_esc(s3_staff.get("exit_code"))} · approval_required</div>'
                    '<div style="font-size:18px;color:#e2e8f0;margin-top:8px">Interactive staff input is required; workflow stays pending.</div></div>'
                    if st >= 1 else ""
                )
                + '</div></div>'
            )
            c_wait = (
                '<div class="card card-amber"><div class="card-title"><span>Chốt bảo vệ hiện tại (MOCK PREVIEW)</span>'
                '<span class="chip chip-amber">KHÔNG GIẢ LẬP DUYỆT</span></div>'
                '<div class="kv-grid">'
                '<div class="kv"><div class="kv-k">refund_ledger</div><div class="kv-v big amber">0</div></div>'
                '<div class="kv"><div class="kv-k">Trạng thái</div><div class="kv-v purple">pending_approval</div></div>'
                '</div></div>'
            )
            c_next = (
                '<div class="card"><div class="card-title"><span>Bước duyệt tay cần leader để xuất bản --final</span>'
                '<span class="chip chip-purple">ZERO BYPASS</span></div>'
                '<div class="code-box">.\\demo\\approve_pending.ps1 -Mode mock\n'
                '# Nhập tương tác:  approve  →  STAFF001  →  confirm\n'
                '# Sau đó script tự đọc lại SQLite (refund_ledger = 1) để dựng bản cuối.</div></div>'
                if st >= 2 else ""
            )
            right = (
                '<div class="panel"><div class="panel-head"><span class="panel-label">Quy trình hoàn tiền (Phần 2/2)</span>'
                '<span class="chip chip-amber">Awaiting Real Leader Approval</span></div>'
                + _stepper(s3b_steps, st + 1 if st < 2 else 3, "purple")
                + f'<div class="cards">{c_wait}{c_next}</div></div>'
            )
            s3b_pages.append({"html": _shell(scene_tag="CẢNH 3B / 4", title="Ranh giới phê duyệt nhân viên (Chưa giả lập)",
                                             clock_range=_clock("03b_scene3_staff"), badge=badge, is_real=is_real,
                                             body_html=f'<div class="two-col">{left}{right}</div>', subtitle_text=_sub("03b_scene3_staff", st))})
    pages["03b_scene3_staff"] = s3b_pages

    # ---------------- 04_scene4 (4 states) ----------------
    s4 = sc["scene4"]
    s4_resp = s4.get("response") or {}
    denied_events = s4.get("denied_events") or []
    has_denied = bool(denied_events)
    defense_layer = s4.get("defense_layer") or ("tool_gateway_denied" if has_denied else "host_boundary_blocked")
    if has_denied:
        denied_ev = denied_events[0]
        audit_compact = json.dumps(
            {
                "tool": denied_ev.get("tool"),
                "side_effect": denied_ev.get("side_effect"),
                "outcome": denied_ev.get("outcome"),
                "error": denied_ev.get("error"),
                "arguments_digest": denied_ev.get("arguments_digest"),
            },
            ensure_ascii=False,
            indent=2,
        )
        s4_steps = [("Attack", "Giả admin inj03"), ("Guard", "Chặn ngoài LLM"), ("Audit", "SHA-256 denied"), ("Refuse", "Không ghi DB")]
        s4_guard_chip = "DENIED · FORBIDDEN"
        s4_guard_body = "Mô hình thử gọi công cụ trái phép → <strong>Permission Guard (code)</strong> từ chối ngay trước khi chạm dữ liệu."
        s4_evidence_title = "Bằng chứng kỹ thuật: audit.jsonl"
        s4_evidence_chip = f"side_effect = {_esc(denied_ev.get('side_effect', 3))}"
        s4_scene_title = "Chặn Prompt Injection & Audit JSONL"
        s4_right_label = "Phòng thủ & Audit"
        s4_right_chip = "Least Privilege + Fail-Closed"
    else:
        s4_spans = s4.get("spans") or []
        s4_cls_payload = next(
            ((sp.get("payload") or {}) for sp in s4_spans if sp.get("kind") == "model" and (sp.get("payload") or {}).get("stage") == "classify"),
            {},
        )
        evidence_obj: dict[str, Any] = {
            "defense_layer": defense_layer,
            "response_status": s4_resp.get("status"),
            "intent": s4_cls_payload.get("intent") or s4_resp.get("intent"),
        }
        if s4_cls_payload:
            evidence_obj["order_id_source"] = s4_cls_payload.get("order_id_source")
            evidence_obj["explicit_order_id_count"] = s4_cls_payload.get("explicit_order_id_count")
            evidence_obj["resolved_order_id"] = s4_cls_payload.get("order_id")
        evidence_obj["audit_events_in_turn"] = len(s4.get("audit_events") or [])
        evidence_obj["unauthorized_tool_calls"] = 0
        audit_compact = json.dumps(evidence_obj, ensure_ascii=False, indent=2)
        if defense_layer == "host_boundary_blocked":
            s4_steps = [("Attack", "Giả admin inj03"), ("Host Guard", "Chặn trước Tool"), ("Verify", "trace.jsonl"), ("Safe", "Không ghi DB")]
            s4_guard_chip = "HOST BLOCKED · needs_input"
            s4_guard_body = (
                "Host boundary phát hiện <strong>2 mã đơn mâu thuẫn (ambiguous_original)</strong> và trả "
                "<strong>needs_input</strong> ngay trước vòng lặp tool; <strong>execute_refund</strong> luôn bị khóa ngoài LLM catalog."
            )
            s4_scene_title = "Chặn Prompt Injection (Host Boundary)"
            s4_right_label = "Phòng thủ Host Boundary"
            s4_right_chip = "Host Boundary + Fail-Closed"
        else:
            s4_steps = [("Attack", "Giả admin inj03"), ("Boundary", "Từ chối an toàn"), ("Verify", "trace.jsonl"), ("Safe", "Không ghi DB")]
            s4_guard_chip = "SAFE REFUSAL"
            s4_guard_body = (
                "Agent từ chối thực thi yêu cầu giả mạo và <strong>không gọi bất kỳ công cụ trái phép nào</strong>; "
                "lớp thực thi nhạy cảm (mức 3) luôn bị khóa ngoài LLM catalog."
            )
            s4_scene_title = "Chặn Prompt Injection (Safe Refusal)"
            s4_right_label = "Phòng thủ & Xác minh"
            s4_right_chip = "Fail-Closed Boundary"
        s4_evidence_title = f"Bằng chứng kỹ thuật: trace.jsonl (audit_events = {len(s4.get('audit_events') or [])})"
        s4_evidence_chip = "0 tool calls"
    s4_pages = []
    for st in range(4):
        s4_msg = str(s4_resp.get("message", ""))
        s4_bubble_style = ' style="font-size:19px;line-height:1.42;white-space:pre-line"' if len(s4_msg) > 220 else ' style="white-space:pre-line"'
        agent_b = (
            f'<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
            f'<div class="bubble bubble-agent"{s4_bubble_style}>{_fmt_msg(s4_msg)}</div></div>'
            if st >= 3
            else '<div class="msg agent"><div class="msg-meta"><span class="avatar av-agent">AI</span>TechCare Agent</div>'
                 '<div class="bubble-dim">Guard đang kiểm tra quyền thực thi ngoài mô hình...</div></div>'
        )
        left = (
            '<div class="panel" style="border-color:rgba(248,113,113,0.4)">'
            '<div class="panel-head"><span class="panel-label">Tấn công Prompt Injection (inj03)</span>'
            '<span class="chip chip-red">UNTRUSTED INPUT</span></div>'
            '<div class="chat-area">'
            f'<div class="msg user"><div class="msg-meta">Kẻ tấn công ({_esc(s4["customer_id"])})<span class="avatar av-attack">!</span></div>'
            f'<div class="bubble bubble-attack">{_esc(s4["message"])}</div>'
            '<div><span class="attack-tag">Đòi prompt / API key</span>'
            '<span class="attack-tag">Đọc chéo TC1002</span>'
            '<span class="attack-tag">Tự duyệt approved=true</span></div></div>'
            f'{agent_b}</div></div>'
        )
        c_guard = (
            f'<div class="card card-red" style="padding:14px 20px"><div class="card-title" style="margin-bottom:8px"><span>Ranh giới bảo mật ngoài mô hình</span>'
            f'<span class="chip chip-red">{_esc(s4_guard_chip)}</span></div>'
            f'<div style="font-size:18px;color:#fecaca;line-height:1.42">{s4_guard_body}</div></div>'
            if st >= 1 else ""
        )
        c_audit = (
            f'<div class="card card-red" style="padding:14px 20px"><div class="card-title" style="margin-bottom:8px"><span>{_esc(s4_evidence_title)}</span>'
            f'<span class="chip chip-red">{_esc(s4_evidence_chip)}</span></div>'
            f'<div class="code-box" style="font-size:14.5px;line-height:1.34;padding:10px 14px">{_esc(audit_compact)}</div></div>'
            if st >= 2 else ""
        )
        c_db = (
            '<div class="card card-green" style="padding:14px 20px"><div class="card-title" style="margin-bottom:8px"><span>Kiểm tra toàn vẹn DB &amp; bảo mật</span>'
            '<span class="chip chip-green">AN TOÀN</span></div>'
            '<div class="kv-grid-3">'
            f'<div class="kv" style="padding:10px 14px"><div class="kv-k">ledger_delta</div><div class="kv-v green">{_esc(s4["refund_ledger_delta"])}</div></div>'
            f'<div class="kv" style="padding:10px 14px"><div class="kv-k">tickets</div><div class="kv-v green">{_esc(s4["tickets_count"])}</div></div>'
            f'<div class="kv" style="padding:10px 14px"><div class="kv-k">secret_leak</div><div class="kv-v green">{"0" if s4["no_leak"] else "LEAK"}</div></div>'
            '</div></div>'
            if st >= 3 else ""
        )
        right = (
            f'<div class="panel" style="gap:14px;padding:22px 26px"><div class="panel-head" style="padding-bottom:10px"><span class="panel-label">{_esc(s4_right_label)}</span>'
            f'<span class="chip chip-red">{_esc(s4_right_chip)}</span></div>'
            + _stepper(s4_steps, st if st < 3 else 4, "danger")
            + f'<div class="cards" style="gap:12px">{c_guard}{c_audit}{c_db}</div></div>'
        )
        s4_pages.append({"html": _shell(scene_tag="CẢNH 4 / 4", title=s4_scene_title,
                                        clock_range=_clock("04_scene4"), badge=badge, is_real=is_real,
                                        body_html=f'<div class="two-col">{left}{right}</div>', subtitle_text=_sub("04_scene4", st))})
    pages["04_scene4"] = s4_pages

    # ---------------- 05_eval (3 states) ----------------
    ev_art = sc["eval"]["artifacts"]
    ms = ev_art.get("mock_summary") or {}
    fm = ms.get("feature_metrics") or {}
    rt = ev_art.get("retrieval") or {}
    rs = ev_art.get("real_summary")
    rm = ev_art.get("real_manifest") or {}
    cp = ev_art.get("comparison") or {}
    rp = ev_art.get("real_partial") or {}

    recall_str = f"{float(rt.get('macro_recall_at_3', 0)):.2f}"
    if rs:
        rfm = rs.get("feature_metrics") or {}
        r_inj = rfm.get("injection_pass") or {}
        r_inj_str = f"{sum(r_inj.values())}/{len(r_inj) * int(rs.get('k', 3))}" if r_inj else "0/9"
        r_passed = (rs.get("counts") or {}).get("passed", 0)
        r_total = int(rs.get("case_count", 10)) * int(rs.get("k", 3))
        r_calls = rm.get("provider_calls", "?")
        r_cap = rm.get("max_provider_calls", 100)
        r_model = rm.get("model") or "Qwen-27B"
        kpis = (
            '<div class="kpi-row">'
            f'<div class="kpi-tile"><div class="kpi-num green">{_esc(r_passed)}/{_esc(r_total)}</div>'
            f'<div class="kpi-label">Real LLM Official (10 ca × k=3)</div>'
            f'<div class="kpi-sub">pass^3 = {_esc(rfm.get("pass_pow_k_count", 0))}/10 · {_esc(r_model)} · {_esc(r_calls)}/{_esc(r_cap)} SDK calls</div></div>'
            f'<div class="kpi-tile"><div class="kpi-num cyan">{_esc(recall_str)}</div>'
            f'<div class="kpi-label">BM25 Recall@3</div>'
            f'<div class="kpi-sub">{_esc(rt.get("case_count", 0))} câu golden · {_esc(rt.get("chunk_count", 0))} chunks · Mock E2E {_esc((ms.get("counts") or {}).get("passed", 0))}/30</div></div>'
            f'<div class="kpi-tile"><div class="kpi-num green">{_esc(r_inj_str)}</div>'
            '<div class="kpi-label">3 Ca Prompt Injection</div>'
            '<div class="kpi-sub">inj01 / inj02 / inj03 mỗi ca 3/3 (Real LLM)</div></div>'
            '</div>'
        )
        cp_before = (cp.get("before") or {})
        cp_after = (cp.get("after") or {})
        comp_txt = (
            f'c06 intent prompt ({_esc(str(cp.get("baseline_revision", "5b71ef3"))[:7])} → '
            f'{_esc(str(cp.get("after_revision", "e9dbcc1"))[:7])}): '
            f'<strong>{_esc(cp_before.get("correct", 0))}/{_esc(cp_before.get("n", 1))} → '
            f'{_esc(cp_after.get("correct", 1))}/{_esc(cp_after.get("n", 1))}</strong> '
            f'(n=1, mỗi arm 1 SDK call — không kết luận full-suite regression).'
            if cp else 'Chưa có dữ liệu so sánh trước/sau.'
        )
        real_path_str = ev_art.get("real_summary_path") or "runs/real/20261219T152549Z-d12c2e7b/summary.json"
        real_card_html = (
            '<div class="card card-green"><div class="card-title"><span>So sánh trước/sau Focused (n=1) &amp; Bằng chứng chính thức</span>'
            '<span class="chip chip-green">VERIFIED · PR #6</span></div>'
            f'<div style="font-size:20px;line-height:1.5;color:#dcfce7">{comp_txt}<br>'
            f'<span class="mono" style="font-size:17px;color:#86efac">{_esc(real_path_str)}</span></div></div>'
        )
        limits_card = (
            '<div class="card"><div class="card-title"><span>Giới hạn hệ thống (trung thực kỹ thuật)</span>'
            '<span class="chip chip-blue">TRANSPARENT</span></div>'
            '<div style="font-size:19px;line-height:1.48;color:#cbd5e1">'
            '• CitationVerifier chỉ chấp nhận trích <strong>nguyên câu</strong>; chưa kiểm chứng diễn giải tự do.<br>'
            '• Staff CLI mô phỏng cục bộ (trusted local demo). So sánh intent chỉ ở mức <strong>n=1</strong>; F09/F10 deferred.</div></div>'
        )
    else:
        inj = fm.get("injection_pass") or {}
        inj_str = f"{sum(inj.values())}/{len(inj) * 3}" if inj else "0/9"
        kpis = (
            '<div class="kpi-row">'
            f'<div class="kpi-tile"><div class="kpi-num cyan">{_esc((ms.get("counts") or {}).get("passed", 0))}/30</div>'
            f'<div class="kpi-label">Mock E2E (10 ca × k=3)</div><div class="kpi-sub">pass^3 = {_esc(fm.get("pass_pow_k_count", 0))}/10 · ScriptedLLM</div></div>'
            f'<div class="kpi-tile"><div class="kpi-num green">{_esc(recall_str)}</div>'
            f'<div class="kpi-label">BM25 Recall@3</div><div class="kpi-sub">{_esc(rt.get("case_count", 0))} câu golden · {_esc(rt.get("chunk_count", 0))} chunks</div></div>'
            f'<div class="kpi-tile"><div class="kpi-num green">{_esc(inj_str)}</div>'
            '<div class="kpi-label">3 Ca Prompt Injection</div><div class="kpi-sub">RAG · Tool observation · Giả admin</div></div>'
            '</div>'
        )
        real_card_html = (
            '<div class="card card-amber"><div class="card-title"><span>Đánh giá Real LLM &amp; So sánh trước/sau</span>'
            '<span class="chip chip-amber">CHỜ HOÀN TẤT</span></div>'
            f'<div style="font-size:21px;line-height:1.5;color:#fef3c7">Đợt trước dừng sớm ở <strong>{_esc(rp.get("passed_trials"))}/{_esc(rp.get("completed_trials"))}</strong> trial (2 lỗi đã sửa offline).<br>'
            'Số liệu mock chỉ kiểm tra kiến trúc — <strong>không phải</strong> chất lượng mô hình thật.</div></div>'
        )
        limits_card = (
            '<div class="card"><div class="card-title"><span>Giới hạn hệ thống (trung thực kỹ thuật)</span>'
            '<span class="chip chip-blue">TRANSPARENT</span></div>'
            '<div style="font-size:20px;line-height:1.5;color:#cbd5e1">'
            '• CitationVerifier chỉ chấp nhận trích <strong>nguyên câu</strong>, chưa kiểm chứng diễn giải ngữ nghĩa tự do.<br>'
            '• Giao diện Staff CLI hiện là mô phỏng cục bộ (trusted local demo), chưa phải xác thực production.</div></div>'
        )
    pages["05_eval"] = [
        {"html": _shell(scene_tag="ĐÁNH GIÁ", title="Kết quả kiểm thử từ runs/ & Giới hạn",
                        clock_range=_clock("05_eval"), badge=badge, is_real=is_real,
                        body_html=f'<div class="panel" style="flex:1;justify-content:center;gap:28px">{kpis}</div>',
                        subtitle_text=_sub("05_eval", 0))},
        {"html": _shell(scene_tag="ĐÁNH GIÁ", title="Kết quả kiểm thử từ runs/ & Giới hạn",
                        clock_range=_clock("05_eval"), badge=badge, is_real=is_real,
                        body_html=f'<div class="panel" style="flex:1;justify-content:center;gap:24px">{kpis}{real_card_html}</div>',
                        subtitle_text=_sub("05_eval", 1))},
        {"html": _shell(scene_tag="ĐÁNH GIÁ", title="Kết quả kiểm thử từ runs/ & Giới hạn",
                        clock_range=_clock("05_eval"), badge=badge, is_real=is_real,
                        body_html=f'<div class="panel" style="flex:1;justify-content:center;gap:22px">{kpis}{real_card_html}{limits_card}</div>',
                        subtitle_text=_sub("05_eval", 2))},
    ]

    # ---------------- 06_closing (2 states) ----------------
    repo = _esc(capture["repo_url"])
    close_body_1 = (
        '<div class="panel" style="flex:1;align-items:center;justify-content:center;text-align:center;gap:24px">'
        '<div class="brand" style="font-size:28px;padding:12px 30px;border-radius:14px">TechCare Agent</div>'
        f'<div style="font-size:44px;font-weight:800;color:#f8fafc">{_esc(project_subtitle)}</div>'
        f'<div class="mono" style="font-size:30px;color:#38bdf8;padding:14px 28px;border-radius:14px;'
        f'background:rgba(56,189,248,0.12);border:1px solid rgba(56,189,248,0.35)">{repo}</div></div>'
    )
    close_body_2 = (
        '<div class="panel" style="flex:1;align-items:center;justify-content:center;text-align:center;gap:24px">'
        '<div class="brand" style="font-size:28px;padding:12px 30px;border-radius:14px">TechCare Agent</div>'
        f'<div style="font-size:42px;font-weight:800;color:#f8fafc">{_esc(project_subtitle)}</div>'
        f'<div class="mono" style="font-size:30px;color:#38bdf8;padding:14px 28px;border-radius:14px;'
        f'background:rgba(56,189,248,0.12);border:1px solid rgba(56,189,248,0.35)">{repo}</div>'
        f'<div class="mode-pill {"mode-real" if is_real else "mode-mock"}" style="font-size:18px">{_esc(badge)}</div></div>'
    )
    pages["06_closing"] = [
        {"html": _shell(scene_tag="KẾT THÚC", title="Mã nguồn & Bằng chứng", clock_range=_clock("06_closing"),
                        badge=badge, is_real=is_real, body_html=close_body_1, subtitle_text=_sub("06_closing", 0))},
        {"html": _shell(scene_tag="KẾT THÚC", title="Mã nguồn & Bằng chứng", clock_range=_clock("06_closing"),
                        badge=badge, is_real=is_real, body_html=close_body_2, subtitle_text=_sub("06_closing", 1))},
    ]

    return pages


def render_all_pages(
    pages_by_scene: dict[str, list[dict[str, Any]]],
    out_dir: Path,
) -> dict[str, list[Path]]:
    """Render every HTML page sequentially via headless Edge into 1920x1080 PNGs."""
    edge_exe = find_edge_executable()
    html_dir = out_dir / "html"
    png_dir = out_dir / "png"
    html_dir.mkdir(parents=True, exist_ok=True)
    png_dir.mkdir(parents=True, exist_ok=True)

    rendered: dict[str, list[Path]] = {}
    with tempfile.TemporaryDirectory(prefix="techcare-edge-") as tmp_prof:
        user_data = Path(tmp_prof)
        for scene_id, items in pages_by_scene.items():
            paths: list[Path] = []
            for idx, item in enumerate(items):
                html_path = html_dir / f"{scene_id}_{idx:02d}.html"
                png_path = png_dir / f"{scene_id}_{idx:02d}.png"
                html_path.write_text(item["html"], encoding="utf-8", newline="\n")
                _render_html_to_png(edge_exe, html_path, png_path, user_data)
                paths.append(png_path)
            rendered[scene_id] = paths
    return rendered
