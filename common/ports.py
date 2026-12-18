"""Dependency direction: feature modules depend on these ports, never each other."""
from pathlib import Path
from typing import Protocol

from common.contracts import (
    AgentRequest, AgentResponse, ApprovalDecision, AuditEvent, CustomerId,
    InventoryItem, JsonObject, LLMReply, MemoryFact, Order, PermissionContext,
    PolicyClaim, RagChunk, RetrievalHit, ReturnRequest, SessionContext,
    SupportTicket, TicketDraft, ToolCall, ToolDefinition, ToolResult, TraceSpan,
    VerificationResult, WorkflowState,
)


class LLMClient(Protocol):
    def complete(self, messages: list[JsonObject], *, tools: list[ToolDefinition],
                 output_schema: JsonObject | None = None) -> LLMReply: ...


class AgentService(Protocol):
    def run(self, request: AgentRequest) -> AgentResponse: ...


class ToolGateway(Protocol):
    def definitions(self) -> list[ToolDefinition]: ...
    def dispatch(self, call: ToolCall, context: PermissionContext) -> ToolResult[JsonObject]: ...


class BusinessStore(Protocol):
    def get_order(self, order_id: str, context: SessionContext) -> ToolResult[Order]: ...
    def get_inventory(self, product_id: str) -> ToolResult[InventoryItem]: ...
    def create_ticket(self, draft: TicketDraft, context: SessionContext) -> ToolResult[SupportTicket]: ...


class MemoryStore(Protocol):
    def remember(self, fact: MemoryFact, context: SessionContext) -> ToolResult[MemoryFact]: ...
    def recall(self, customer_id: CustomerId, keys: list[str] | None,
               context: SessionContext) -> ToolResult[list[MemoryFact]]: ...


class Retriever(Protocol):
    def ingest(self, documents_dir: Path) -> list[RagChunk]: ...
    def search(self, query: str, *, top_k: int = 3) -> list[RetrievalHit]: ...


class CitationVerifier(Protocol):
    def verify(self, claims: list[PolicyClaim], hits: list[RetrievalHit]) -> VerificationResult: ...


class WorkflowService(Protocol):
    def submit(self, request: ReturnRequest, context: SessionContext) -> WorkflowState: ...
    # Only the trusted CLI adapter may call resume; never register as an LLM tool.
    def resume(self, workflow_id: str, decision: ApprovalDecision) -> WorkflowState: ...


class AuditSink(Protocol):
    def append(self, event: AuditEvent) -> None: ...


class TraceSink(Protocol):
    def append(self, span: TraceSpan) -> None: ...
