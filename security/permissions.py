"""Minimal fail-closed Phase 0 guard. Approval records are never capabilities."""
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
        # Phase 0 has no trusted approval capability: cannot execute level 3.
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
    audit.append(AuditEvent(
        event_id=str(uuid4()), run_id=context.session.run_id,
        session_id=context.session.session_id, customer_id=context.session.customer.customer_id,
        tool=definition.name if definition else "unregistered_tool",
        side_effect=definition.side_effect if definition else SideEffect.SENSITIVE_WRITE,
        outcome=outcome, call_id=call.call_id,
        arguments_digest=hashlib.sha256(json.dumps(call.arguments, sort_keys=True).encode()).hexdigest(),
        error=error, tainted=context.tainted,
    ))
