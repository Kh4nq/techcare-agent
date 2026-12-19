"""Host-only adapter. Never import or register this function in tool catalogs."""
from datetime import timedelta
import re
import sys

from common.contracts import ApprovalDecision, ErrorCode, ReturnRequest, utc_now
from common.errors import TechCareError


# Process-local provenance, not production authentication. Serialized decisions
# never enter this registry. Restart requires a new interactive staff decision.
_ISSUED: dict[int, tuple[ApprovalDecision, str]] = {}
_MAX_AGE = timedelta(minutes=15)


def _request_payload(request: ReturnRequest) -> str:
    return request.model_dump_json()


def _verify_staff_decision(request: ReturnRequest, decision: ApprovalDecision) -> None:
    issued = _ISSUED.get(id(decision))
    age = utc_now() - decision.decided_at
    if (issued is None or issued[0] is not decision
            or issued[1] != _request_payload(request)
            or decision.request_id != request.request_id
            or not timedelta(0) <= age <= _MAX_AGE):
        raise TechCareError(ErrorCode.FORBIDDEN, "A fresh decision from the staff interface is required")


def read_staff_decision(request: ReturnRequest) -> ApprovalDecision:
    """Read explicit approval from the local staff terminal; no input stays pending."""
    if not sys.stdin.isatty():
        raise TechCareError(ErrorCode.APPROVAL_REQUIRED, "Interactive staff input is required")
    print(f"Customer: {request.customer_id}; order: {request.order_id}; "
          f"kind: {request.kind.value}; amount: {request.amount_vnd} VND (simulated)")
    try:
        action = input("Decision [approve/reject; blank keeps pending]: ").strip().lower()
        if action not in {"approve", "reject"}:
            raise TechCareError(ErrorCode.APPROVAL_REQUIRED, "No explicit staff decision; request stays pending")
        staff_id = input("Staff ID: ").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", staff_id):
            raise TechCareError(ErrorCode.INVALID_INPUT, "Enter a valid local staff ID")
        if action == "approve":
            confirmation = input(
                "Confirm invoice, box/accessories, serial and policy eligibility; "
                "no user damage or FINAL-SALE change-of-mind; returned goods received. "
                "Type confirm: "
            ).strip().lower()
            if confirmation != "confirm":
                raise TechCareError(ErrorCode.APPROVAL_REQUIRED, "Eligibility was not confirmed; request stays pending")
    except (EOFError, KeyboardInterrupt):
        raise TechCareError(ErrorCode.APPROVAL_REQUIRED, "No staff input; request stays pending") from None
    now = utc_now()
    for key, (old, _) in list(_ISSUED.items()):
        if now - old.decided_at > _MAX_AGE:
            del _ISSUED[key]
    if len(_ISSUED) >= 256:
        raise TechCareError(ErrorCode.INTERNAL, "Too many active staff decisions; retry later")
    decision = ApprovalDecision(
        request_id=request.request_id, approved=action == "approve", staff_id=staff_id,
        decided_at=now, reason="Staff confirmed eligibility and receipt" if action == "approve" else "Staff rejected request",
    )
    _ISSUED[id(decision)] = (decision, _request_payload(request))
    return decision
