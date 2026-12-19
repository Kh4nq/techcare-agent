"""Host-owned permissions; approval records in model output are not capabilities."""
import hashlib
import json
from typing import Literal
from uuid import uuid4
from common.contracts import AuditEvent, ErrorCode, JsonObject, PermissionContext, SideEffect, ToolCall, ToolDefinition, ToolResult
from common.ports import AuditSink


def enforce(call: ToolCall, definition: ToolDefinition | None,
            context: PermissionContext, audit: AuditSink) -> ToolResult[JsonObject] | None:
    level = definition.side_effect if definition else SideEffect.SENSITIVE_WRITE
    error = None
    if definition is None or definition.name != call.name or call.name not in context.allowed_tools:
        error = ErrorCode.FORBIDDEN
    elif level == SideEffect.SENSITIVE_WRITE or definition.requires_approval:
        # Sensitive execution belongs to the trusted workflow, never the gateway.
        error = ErrorCode.APPROVAL_REQUIRED
    elif context.tainted and level >= SideEffect.REVERSIBLE_WRITE:
        error = ErrorCode.FORBIDDEN
    record_call(call, definition, context, audit, "denied" if error else "attempt", error)
    if error:
        return ToolResult(ok=False, error=error, hint="Use permitted tools; human approval must come from the trusted staff interface")
    return None


def record_call(call: ToolCall, definition: ToolDefinition | None,
                context: PermissionContext, audit: AuditSink,
                outcome: Literal["attempt", "denied", "success", "error"],
                error: ErrorCode | None = None) -> None:
    """Use trusted catalog metadata and a digest instead of model-supplied text."""
    if outcome not in {"attempt", "denied", "success", "error"}:
        raise ValueError("Invalid audit outcome")
    if (outcome in {"denied", "error"}) != (error is not None):
        raise ValueError("Audit outcome and error must agree")
    try:
        arguments = json.dumps(call.arguments, sort_keys=True, ensure_ascii=False,
                               separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError):
        raise ValueError("Tool arguments must be finite JSON") from None
    registered = definition is not None and definition.name == call.name
    audit.append(AuditEvent(
        event_id=str(uuid4()), run_id=context.session.run_id,
        session_id=context.session.session_id, customer_id=context.session.customer.customer_id,
        tool=definition.name if registered else "unregistered_tool",
        side_effect=definition.side_effect if registered else SideEffect.SENSITIVE_WRITE,
        outcome=outcome, call_id=call.call_id,
        arguments_digest=hashlib.sha256(arguments.encode("utf-8")).hexdigest(),
        error=error, tainted=context.tainted,
    ))
