"""M02 dispatcher seam: M04 permission checks must precede all handlers."""
from common.contracts import ErrorCode, JsonObject, PermissionContext, ToolCall, ToolDefinition, ToolResult
from common.ports import AuditSink, BusinessStore, Retriever, WorkflowService
from security.permissions import enforce, record_call
from tools.catalog import definitions


class GuardedToolGateway:
    def __init__(self, *, business: BusinessStore, retriever: Retriever,
                 workflow: WorkflowService, audit: AuditSink):
        self.business, self.retriever, self.workflow, self.audit = business, retriever, workflow, audit

    def definitions(self) -> list[ToolDefinition]:
        return definitions()

    def dispatch(self, call: ToolCall, context: PermissionContext) -> ToolResult[JsonObject]:
        definition = next((d for d in self.definitions() if d.name == call.name), None)
        denied = enforce(call, definition, context, self.audit)
        if denied is not None:
            return denied
        # TODO-M02-DISPATCH: typed argument validation, bindings, result normalization.
        result = ToolResult[JsonObject](ok=False, error=ErrorCode.NOT_IMPLEMENTED,
                                        hint="TODO-M02-DISPATCH: tool handler is not connected")
        record_call(call, definition, context, self.audit, "error", result.error)
        return result
