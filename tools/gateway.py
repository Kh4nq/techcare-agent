"""Guarded tool dispatcher: permission enforcement must precede every handler."""
import hashlib
import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from common.contracts import (
    Contract,
    ErrorCode,
    JsonObject,
    Order,
    OrderId,
    PermissionContext,
    ReturnKind,
    ReturnRequest,
    SessionContext,
    TicketDraft,
    ToolCall,
    ToolDefinition,
    ToolResult,
    WorkflowStatus,
)
from common.errors import FeatureNotImplemented, TechCareError
from common.ports import AuditSink, BusinessStore, Retriever, WorkflowService
from security.permissions import enforce, record_call
from tools.catalog import InventoryQuery, OrderQuery, PolicyQuery, ReturnDraft, definitions

_POLICY_TOP_K = 3


class _TicketInput(Contract):
    """LLM-facing ticket input schema; idempotency_key is always bound by the host."""

    subject: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=2000)
    order_id: OrderId | None = None


def _canonical_digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _ticket_idempotency_key(context: SessionContext, parsed: _TicketInput) -> str:
    digest = _canonical_digest(
        {
            "customer_id": context.customer.customer_id,
            "session_id": context.session_id,
            "run_id": context.run_id,
            "subject": parsed.subject,
            "description": parsed.description,
            "order_id": parsed.order_id,
        }
    )
    return f"ticket-{digest[:24]}"


def _return_identifiers(
    context: SessionContext,
    order: Order,
    kind: ReturnKind,
) -> tuple[str, str]:
    digest = _canonical_digest(
        {
            "customer_id": order.customer_id,
            "session_id": context.session_id,
            "run_id": context.run_id,
            "order_id": order.order_id,
            "kind": kind.value,
        }
    )
    return f"REQ-{digest[:12].upper()}", f"return-{digest[:24]}"


def _normalize_result(result: ToolResult[Any]) -> ToolResult[JsonObject]:
    if not result.ok:
        return ToolResult[JsonObject](ok=False, error=result.error, hint=result.hint)
    payload = result.data
    if isinstance(payload, BaseModel):
        return ToolResult[JsonObject](ok=True, data=payload.model_dump(mode="json"))
    if isinstance(payload, dict):
        return ToolResult[JsonObject](ok=True, data=payload)
    return ToolResult[JsonObject](ok=True, data={"value": payload})


class GuardedToolGateway:
    """Validates tool arguments, enforces permissions, binds host fields, and records audit outcomes."""

    def __init__(
        self,
        *,
        business: BusinessStore,
        retriever: Retriever,
        workflow: WorkflowService,
        audit: AuditSink,
    ):
        self.business = business
        self.retriever = retriever
        self.workflow = workflow
        self.audit = audit
        self._definitions = tuple(definitions())

    def definitions(self) -> list[ToolDefinition]:
        return list(self._definitions)

    def _handle_call(self, call: ToolCall, context: PermissionContext) -> ToolResult[JsonObject]:
        session = context.session

        if call.name == "lookup_order":
            args = OrderQuery.model_validate(call.arguments)
            return _normalize_result(self.business.get_order(args.order_id, session))

        if call.name == "lookup_inventory":
            args = InventoryQuery.model_validate(call.arguments)
            return _normalize_result(self.business.get_inventory(args.product_id))

        if call.name == "search_policy":
            args = PolicyQuery.model_validate(call.arguments)
            if not args.query.strip():
                return ToolResult[JsonObject](
                    ok=False,
                    error=ErrorCode.INVALID_INPUT,
                    hint="Policy search query must not be blank.",
                )
            hits = list(self.retriever.search(args.query, top_k=_POLICY_TOP_K))[:_POLICY_TOP_K]
            return ToolResult[JsonObject](
                ok=True,
                data={"hits": [hit.model_dump(mode="json") for hit in hits], "count": len(hits)},
            )

        if call.name == "create_ticket":
            parsed = _TicketInput.model_validate(call.arguments)
            if not parsed.subject.strip() or not parsed.description.strip():
                return ToolResult[JsonObject](
                    ok=False,
                    error=ErrorCode.INVALID_INPUT,
                    hint="Ticket subject and description must not be blank.",
                )
            draft = TicketDraft(
                subject=parsed.subject,
                description=parsed.description,
                order_id=parsed.order_id,
                idempotency_key=_ticket_idempotency_key(session, parsed),
            )
            return _normalize_result(self.business.create_ticket(draft, session))

        if call.name == "request_return":
            parsed = ReturnDraft.model_validate(call.arguments)
            if not parsed.reason.strip():
                return ToolResult[JsonObject](
                    ok=False,
                    error=ErrorCode.INVALID_INPUT,
                    hint="Return request reason must not be blank.",
                )
            order_result = self.business.get_order(parsed.order_id, session)
            if not order_result.ok or order_result.data is None:
                return ToolResult[JsonObject](
                    ok=False,
                    error=order_result.error or ErrorCode.NOT_FOUND,
                    hint=order_result.hint or "Order could not be verified for this customer.",
                )
            order = order_result.data
            if order.total_vnd <= 0:
                return ToolResult[JsonObject](
                    ok=False,
                    error=ErrorCode.INVALID_INPUT,
                    hint="Order total must be positive before submitting a return or refund request.",
                )
            kind = ReturnKind(parsed.kind)
            request_id, idempotency_key = _return_identifiers(session, order, kind)
            return_request = ReturnRequest(
                request_id=request_id,
                customer_id=order.customer_id,
                order_id=order.order_id,
                kind=kind,
                reason=parsed.reason,
                amount_vnd=order.total_vnd,
                idempotency_key=idempotency_key,
            )
            state = self.workflow.submit(return_request, session)
            if state.status in {WorkflowStatus.APPROVED, WorkflowStatus.EXECUTED}:
                return ToolResult[JsonObject](
                    ok=False,
                    error=ErrorCode.FORBIDDEN,
                    hint="Return request must remain pending human approval and cannot execute directly.",
                )
            if state.status == WorkflowStatus.ERROR:
                return ToolResult[JsonObject](
                    ok=False,
                    error=ErrorCode.INTERNAL,
                    hint="Return workflow failed to record the pending approval request.",
                )
            return ToolResult[JsonObject](ok=True, data=state.model_dump(mode="json"))

        return ToolResult[JsonObject](
            ok=False,
            error=ErrorCode.FORBIDDEN,
            hint="Use only permitted catalog tools.",
        )

    def dispatch(self, call: ToolCall, context: PermissionContext) -> ToolResult[JsonObject]:
        definition = next((d for d in self._definitions if d.name == call.name), None)
        denied = enforce(call, definition, context, self.audit)
        if denied is not None:
            return denied

        try:
            result = self._handle_call(call, context)
        except ValidationError:
            result = ToolResult[JsonObject](
                ok=False,
                error=ErrorCode.INVALID_INPUT,
                hint=(
                    "Tool arguments do not match the required schema or include "
                    "host-managed fields that cannot be supplied by the model."
                ),
            )
        except TechCareError as exc:
            result = ToolResult[JsonObject](ok=False, error=exc.code, hint=exc.hint)
        except FeatureNotImplemented as exc:
            result = ToolResult[JsonObject](
                ok=False,
                error=ErrorCode.NOT_IMPLEMENTED,
                hint=f"{exc.todo_id}: downstream handler is not implemented.",
            )
        except TimeoutError:
            result = ToolResult[JsonObject](
                ok=False,
                error=ErrorCode.TIMEOUT,
                hint="Tool operation timed out; retry safely with the host-managed request.",
            )
        except Exception:
            result = ToolResult[JsonObject](
                ok=False,
                error=ErrorCode.INTERNAL,
                hint="Tool execution failed due to an internal error.",
            )

        record_call(
            call,
            definition,
            context,
            self.audit,
            "success" if result.ok else "error",
            result.error,
        )
        return result
