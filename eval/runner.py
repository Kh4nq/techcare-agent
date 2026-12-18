"""Evaluation plumbing. Phase 0 records unimplemented features, never fake passes."""
import argparse
import hashlib
import json
import platform
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import distributions
from pathlib import Path
from uuid import uuid4

from agent.core import ScaffoldAgent
from agent.trace import JsonlTrace
from common.config import ROOT, Settings
from common.contracts import AgentRequest, CustomerIdentity, EvalResult, SessionContext, TraceSpan
from eval.dataset import load_cases
from common.errors import FeatureNotImplemented, TechCareError


def run_suite(*, mode: str, k: int, label: str, settings: Settings) -> tuple[Path, dict]:
    if mode not in {"mock", "real"}:
        raise ValueError("Expected mock or real mode")
    if k < 3:
        raise ValueError("k must be >= 3")
    if mode == "real":
        settings.require_real()
        # Explicitly do not call any provider in Phase 0.
        raise FeatureNotImplemented("TODO-M01-REAL-EVAL")
    case_path = ROOT / "eval/cases.json"
    cases = load_cases(case_path)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = settings.resolve(settings.runs_dir) / mode / f"{stamp}-{uuid4().hex[:8]}"
    out.mkdir(parents=True)
    results = []
    agent = ScaffoldAgent()  # TODO-M01-EVAL: replace with per-case composition + isolated state.
    for case in cases:
        for rep in range(1, k + 1):
            run_id = f"{case.id}-{rep}"
            trace_path = out / f"{run_id}.trace.jsonl"
            audit_path = out / f"{run_id}.audit.jsonl"
            # Empty audit means no tool call occurred, not that audit was verified.
            audit_path.touch()
            trace = JsonlTrace(trace_path)
            try:
                for turn in case.turns:
                    agent.run(AgentRequest(message=turn.message, context=SessionContext(
                        customer=CustomerIdentity(customer_id=case.customer_id),
                        session_id=turn.session_id, run_id=run_id,
                    )))
                raise FeatureNotImplemented("TODO-M01-STATE-AND-TRACE-ORACLE")
            except FeatureNotImplemented as exc:
                status, detail = "not_implemented", exc.todo_id
            except Exception:
                status, detail = "error", "Unexpected evaluation error; inspect locally without publishing raw exceptions"
            trace.append(TraceSpan(run_id=run_id, case_id=case.id, seq=0, kind="error",
                                   payload={"status": status, "todo": detail}, duration_ms=0))
            results.append(EvalResult(case_id=case.id, repetition=rep, mode=mode,
                                      status=status, detail=detail, trace_path=trace_path.name,
                                      audit_path=audit_path.name))
    counts = Counter(r.status for r in results)
    summary = {"mode": mode, "label": label, "k": k, "case_count": len(cases),
               "counts": dict(counts), "feature_metrics": None,
               "notice": "Scaffold plumbing only; product quality and pass^k are pending"}
    manifest = {"created_at": stamp, "seed": settings.seed, "python": platform.python_version(),
                "cases_sha256": hashlib.sha256(case_path.read_bytes()).hexdigest(),
                "dependencies": {d.metadata["Name"]: d.version for d in distributions()},
                "config": {"max_steps": settings.max_steps, "schema_retries": settings.schema_retries},
                "code_revision": "uncommitted-phase-0", "model": None, "provider_calls": 0}
    (out / "results.jsonl").write_text("".join(r.model_dump_json() + "\n" for r in results), encoding="utf-8")
    for name, payload in [("summary.json", summary), ("manifest.json", manifest)]:
        (out / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out, summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--label", default="phase0")
    args = parser.parse_args()
    try:
        out, summary = run_suite(mode=args.mode, k=args.k, label=args.label, settings=Settings())
    except (ValueError, FeatureNotImplemented, TechCareError) as exc:
        print(str(exc))
        return 2
    print(json.dumps({"output": str(out), **summary}, ensure_ascii=False))
    # Nonzero when any case is incomplete; CI must not mistake plumbing for success.
    return 0 if summary["counts"].get("passed") == 10 * args.k else 1


if __name__ == "__main__":
    raise SystemExit(main())
