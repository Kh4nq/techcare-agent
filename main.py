"""CLI entry point for TechCare Agent: check, customer chat, and trusted staff approval."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

from agent.bootstrap import compose_runtime
from common.config import ROOT, Settings
from common.contracts import (
    AgentRequest,
    ApprovalDecision,
    CustomerIdentity,
    LLMReply,
    ReturnKind,
    ReturnRequest,
    SessionContext,
    utc_now,
)
from common.errors import FeatureNotImplemented, TechCareError
from common.testing import ScriptedLLM
from tools.fixtures import validate_fixtures


def _load_customer(customer_id: str, settings: Settings) -> CustomerIdentity:
    customers_path = settings.resolve(settings.data_dir) / "customers.json"
    raw = json.loads(customers_path.read_text(encoding="utf-8"))
    for item in raw:
        if item.get("customer_id") == customer_id:
            return CustomerIdentity.model_validate(item)
    raise ValueError(f"Unknown fixture customer_id: {customer_id}")


def _load_scripted_llm(script_path: Path) -> ScriptedLLM:
    raw = json.loads(script_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError("Script file must contain a non-empty JSON list of LLMReply objects")
    replies = [LLMReply.model_validate(item) for item in raw]
    return ScriptedLLM(replies)


def _format_response(response) -> str:
    payload = response.model_dump(mode="json", exclude_none=True)
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _cmd_check(settings: Settings) -> int:
    llm_configured = bool(
        settings.llm_base_url and settings.llm_model and settings.llm_api_key.get_secret_value()
    )
    print(
        json.dumps(
            {
                "phase": "m01-core",
                "mode": settings.mode,
                "llm_configured": llm_configured,
                "fixtures": validate_fixtures(ROOT),
                "provider_calls": 0,
            },
            ensure_ascii=False,
        )
    )
    return 0


def _cmd_chat(args: argparse.Namespace, settings: Settings) -> int:
    try:
        customer = _load_customer(args.customer, settings)
    except (ValueError, OSError) as exc:
        print(f"invalid_input: {exc}")
        return 2

    llm = None
    if args.script is not None:
        try:
            llm = _load_scripted_llm(args.script)
        except Exception as exc:
            print("invalid_input: Unable to load script file")
            return 2
    elif settings.mode == "real":
        try:
            settings.require_real()
        except TechCareError as exc:
            print(str(exc))
            return 2
    else:
        print(
            "Chế độ mock không gọi LLM thật. Dùng --script <file.json> để kiểm tra CLI offline "
            "hoặc cấu hình TECHCARE_MODE=real khi được leader cho phép."
        )
        return 2

    runtime = compose_runtime(settings, llm=llm)
    session_id = args.session or f"cli-{uuid4().hex[:8]}"

    def _handle_turn(message: str) -> int:
        run_id = f"{session_id}-{uuid4().hex[:6]}"
        request = AgentRequest(
            message=message,
            context=SessionContext(customer=customer, session_id=session_id, run_id=run_id),
        )
        try:
            response = runtime.agent.run(request)
        except FeatureNotImplemented as exc:
            print(f"{exc.todo_id}: module chưa được triển khai (chờ tích hợp M02–M04)")
            return 2
        except TechCareError as exc:
            print(str(exc))
            return 1
        except AssertionError as exc:
            print(f"script_error: {exc}")
            return 2
        print(_format_response(response))
        return 0 if response.error is None else 1

    if args.message:
        return _handle_turn(args.message)

    print(f"TechCare CLI chat (customer={customer.customer_id}, session={session_id}). Nhập 'exit' để thoát.")
    exit_code = 0
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line or line.lower() in {"exit", "quit"}:
            break
        exit_code = _handle_turn(line)
    return exit_code


def _cmd_staff(args: argparse.Namespace, settings: Settings) -> int:
    """Trusted staff CLI boundary; separated from customer chat and never exposed to the LLM."""
    if not args.workflow_id:
        print("invalid_input: --workflow-id is required for trusted staff resume")
        return 2

    runtime = compose_runtime(settings)
    decision: ApprovalDecision | None = None

    if args.decision in {"approve", "reject"}:
        if not args.request_id:
            print("invalid_input: --request-id is required when passing --decision")
            return 2
        decision = ApprovalDecision(
            request_id=args.request_id,
            approved=(args.decision == "approve"),
            staff_id=args.staff_id,
            decided_at=utc_now(),
            reason=args.reason or ("Approved via trusted staff CLI" if args.decision == "approve" else "Rejected via trusted staff CLI"),
        )
    else:
        if not sys.stdin or not sys.stdin.isatty():
            print("Không có đầu vào nhân viên; yêu cầu giữ nguyên trạng thái pending_approval.")
            return 2
        try:
            from workflow.staff import read_staff_decision

            if not args.request_id or not args.order_id or not args.customer or args.amount_vnd <= 0:
                print(
                    "invalid_input: Interactive staff review requires --request-id, --customer, --order-id, and --amount-vnd "
                    "(or pass --decision approve|reject with --request-id)"
                )
                return 2
            placeholder_req = ReturnRequest(
                request_id=args.request_id,
                customer_id=args.customer,
                order_id=args.order_id,
                kind=ReturnKind(args.kind),
                reason=args.reason or "Staff CLI review",
                amount_vnd=args.amount_vnd,
                idempotency_key=f"staff-cli:{args.request_id}",
            )
            decision = read_staff_decision(placeholder_req)
        except FeatureNotImplemented as exc:
            print(f"{exc.todo_id}: trusted staff adapter chưa triển khai (M04); giữ nguyên pending_approval")
            return 2
        except EOFError:
            print("Không có đầu vào nhân viên; giữ nguyên trạng thái pending_approval.")
            return 2

    try:
        state = runtime.workflow.resume(args.workflow_id, decision)
    except FeatureNotImplemented as exc:
        print(f"{exc.todo_id}: workflow resume chưa triển khai (M04); không thực thi thay đổi")
        return 2
    except TechCareError as exc:
        print(str(exc))
        return 1

    print(json.dumps(state.model_dump(mode="json", exclude_none=True), ensure_ascii=False, indent=2))
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TechCare Agent CLI")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("check", help="Validate fixtures and local offline configuration")

    chat_p = sub.add_parser("chat", help="Run customer helpdesk session")
    chat_p.add_argument("--customer", default="CUS001", help="Fixture customer ID (default: CUS001)")
    chat_p.add_argument("--session", default=None, help="Session identifier")
    chat_p.add_argument("--message", default=None, help="Single-turn message (non-interactive)")
    chat_p.add_argument("--script", type=Path, default=None, help="ScriptedLLM JSON replies file for offline mock testing")

    staff_p = sub.add_parser("staff", help="Trusted staff approval/rejection interface (isolated from LLM)")
    staff_p.add_argument("--workflow-id", default=None, help="Pending workflow ID to resume")
    staff_p.add_argument("--request-id", default=None, help="Return/refund request ID")
    staff_p.add_argument("--decision", choices=["approve", "reject"], default=None, help="Explicit staff decision")
    staff_p.add_argument("--staff-id", default="staff-local", help="Trusted local staff identifier")
    staff_p.add_argument("--reason", default="", help="Staff decision reason")
    staff_p.add_argument("--customer", default="CUS001", help="Customer ID for interactive review")
    staff_p.add_argument("--order-id", default=None, help="Order ID for interactive review")
    staff_p.add_argument("--kind", choices=["return", "refund"], default="refund")
    staff_p.add_argument("--amount-vnd", type=int, default=0)
    return parser


def _run_cli(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    settings = Settings()
    command = args.command or "check"
    if command == "check":
        return _cmd_check(settings)
    if command == "chat":
        return _cmd_chat(args, settings)
    if command == "staff":
        return _cmd_staff(args, settings)
    return 2


def main() -> int:
    return _run_cli()


if __name__ == "__main__":
    raise SystemExit(main())
