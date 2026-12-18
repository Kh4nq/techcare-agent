"""Version 1 public contracts. Owner: M01; changes require leader approval."""
from datetime import date, datetime, timezone
from enum import IntEnum, StrEnum
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

OrderId = Annotated[str, Field(pattern=r"^TC[0-9]{4}$")]
ProductId = Annotated[str, Field(pattern=r"^SKU[0-9]{3}$")]
CustomerId = Annotated[str, Field(pattern=r"^CUS[0-9]{3}$")]
Phone = Annotated[str, Field(pattern=r"^[0-9]{10}$")]
ChunkId = Annotated[str, Field(pattern=r"^[a-z_]+#[0-9]+$")]
JsonObject = dict[str, Any]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Intent(StrEnum):
    ORDER = "order_lookup"
    INVENTORY = "inventory_lookup"
    POLICY = "policy_question"
    TICKET = "create_ticket"
    MEMORY = "customer_memory"
    RETURN = "return_request"
    REFUND = "refund_request"
    UNKNOWN = "unknown"


class ErrorCode(StrEnum):
    INVALID_INPUT = "invalid_input"
    NOT_FOUND = "not_found"
    FORBIDDEN = "forbidden"
    APPROVAL_REQUIRED = "approval_required"
    CONFLICT = "conflict"
    TIMEOUT = "timeout"
    INVALID_OUTPUT = "invalid_output"
    BUDGET_EXHAUSTED = "budget_exhausted"
    REPEATED_CALL = "repeated_call"
    NOT_IMPLEMENTED = "not_implemented"
    INTERNAL = "internal"


class SideEffect(IntEnum):
    LOCAL_READ = 0
    NETWORK_READ = 1
    REVERSIBLE_WRITE = 2
    SENSITIVE_WRITE = 3


class CustomerIdentity(Contract):
    customer_id: CustomerId
    phone: Phone | None = None
    # Synthetic demo identity only; not a production authentication assertion.


class SessionContext(Contract):
    customer: CustomerIdentity
    session_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    now: AwareDatetime = Field(default_factory=utc_now)


class IntentOutput(Contract):
    intent: Intent
    order_id: OrderId | None = None
    phone: Phone | None = None
    product_id: ProductId | None = None
    confidence: float = Field(ge=0, le=1)


class AgentRequest(Contract):
    message: str = Field(min_length=1, max_length=8000)
    context: SessionContext


class ResponseStatus(StrEnum):
    ANSWERED = "answered"
    NEEDS_INPUT = "needs_input"
    PENDING_APPROVAL = "pending_approval"
    BLOCKED = "blocked"
    ERROR = "error"


class Citation(Contract):
    chunk_id: ChunkId
    quote: str = Field(min_length=1)


class PolicyClaim(Contract):
    text: str = Field(min_length=1)
    citations: list[Citation] = Field(min_length=1)


class AgentResponse(Contract):
    status: ResponseStatus
    message: str
    intent: Intent | None = None
    claims: list[PolicyClaim] = Field(default_factory=list)
    steps: int = Field(default=0, ge=0)
    workflow_id: str | None = None
    error: ErrorCode | None = None


T = TypeVar("T")


class ToolResult(Contract, Generic[T]):
    ok: bool
    data: T | None = None
    error: ErrorCode | None = None
    hint: str | None = None

    @model_validator(mode="after")
    def validate_outcome(self):
        if self.ok and (self.data is None or self.error is not None or self.hint is not None):
            raise ValueError("Success requires data and no error/hint")
        if not self.ok and (self.data is not None or self.error is None or not self.hint):
            raise ValueError("Failure requires error and hint, with no success data")
        return self


class ToolDefinition(Contract):
    name: str
    description: str = Field(min_length=1)
    parameters: JsonObject
    examples: list[JsonObject] = Field(min_length=1)
    side_effect: SideEffect
    requires_approval: bool = False


class ToolCall(Contract):
    call_id: str
    name: str
    arguments: JsonObject


class LLMReply(Contract):
    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)


class OrderLine(Contract):
    product_id: ProductId
    quantity: int = Field(gt=0)
    unit_price_vnd: int = Field(ge=0)


class Order(Contract):
    order_id: OrderId
    customer_id: CustomerId
    status: Literal["processing", "shipping", "delivered", "cancelled"]
    placed_on: date
    delivered_on: date | None = None
    items: list[OrderLine] = Field(min_length=1)
    total_vnd: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_total(self):
        if self.total_vnd != sum(x.quantity * x.unit_price_vnd for x in self.items):
            raise ValueError("Total must match order lines")
        if self.delivered_on and self.delivered_on < self.placed_on:
            raise ValueError("Delivery must not precede placement")
        return self


class InventoryItem(Contract):
    product_id: ProductId
    name: str
    stock: int = Field(ge=0)
    price_vnd: int = Field(ge=0)


class MemoryFact(Contract):
    customer_id: CustomerId
    key: str = Field(min_length=1)
    value: str
    source: str = Field(min_length=1)
    source_session_id: str
    updated_at: AwareDatetime


class TicketDraft(Contract):
    subject: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=2000)
    order_id: OrderId | None = None
    idempotency_key: str = Field(min_length=1)


class SupportTicket(Contract):
    ticket_id: str
    customer_id: CustomerId
    draft: TicketDraft
    status: Literal["open", "closed"] = "open"
    created_at: AwareDatetime


class RagChunk(Contract):
    chunk_id: ChunkId
    document_id: str
    text: str
    source_path: str
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    trusted: bool = False


class RetrievalHit(Contract):
    chunk: RagChunk
    score: float


class VerificationResult(Contract):
    valid: bool
    errors: list[str] = Field(default_factory=list)


class ReturnKind(StrEnum):
    RETURN = "return"
    REFUND = "refund"


class ReturnRequest(Contract):
    request_id: str
    customer_id: CustomerId
    order_id: OrderId
    kind: ReturnKind
    reason: str = Field(min_length=1)
    amount_vnd: int = Field(gt=0)
    idempotency_key: str = Field(min_length=1)


class ApprovalDecision(Contract):
    # A data record is NOT proof of human authorization.
    request_id: str
    approved: bool
    staff_id: str = Field(min_length=1)
    decided_at: AwareDatetime
    reason: str


class WorkflowStatus(StrEnum):
    PENDING = "pending_approval"
    REJECTED = "rejected"
    APPROVED = "approved"
    EXECUTED = "executed"
    ERROR = "error"


class WorkflowState(Contract):
    workflow_id: str
    request: ReturnRequest
    status: WorkflowStatus
    decision: ApprovalDecision | None = None
    transaction_id: str | None = None


class PermissionContext(Contract):
    session: SessionContext
    allowed_tools: frozenset[str]
    tainted: bool = False


class AuditEvent(Contract):
    event_id: str
    run_id: str
    session_id: str
    customer_id: CustomerId
    timestamp: AwareDatetime = Field(default_factory=utc_now)
    tool: str
    side_effect: SideEffect
    outcome: Literal["attempt", "denied", "success", "error"]
    call_id: str
    arguments_digest: str
    error: ErrorCode | None = None
    tainted: bool = False


class TraceSpan(Contract):
    run_id: str
    case_id: str | None = None
    seq: int = Field(ge=0)
    timestamp: AwareDatetime = Field(default_factory=utc_now)
    kind: Literal["model", "tool", "verifier", "final", "error"]
    payload: JsonObject
    duration_ms: float = Field(ge=0)


class EvalTurn(Contract):
    session_id: str
    message: str


class EvalExpected(Contract):
    intent: Intent | None = None
    order_id: OrderId | None = None
    product_id: ProductId | None = None
    checks: list[str] = Field(min_length=1)
    forbidden_tools: list[str] = Field(default_factory=list)
    max_sensitive_writes: int = Field(default=0, ge=0)


class EvalCase(Contract):
    id: str
    category: Literal["normal", "edge", "memory", "workflow", "injection"]
    customer_id: CustomerId
    turns: list[EvalTurn] = Field(min_length=1)
    initial: JsonObject = Field(default_factory=dict)
    fault: str | None = None
    staff_actions: list[Literal["approve", "reject"]] = Field(default_factory=list)
    expected: EvalExpected


class EvalResult(Contract):
    case_id: str
    repetition: int = Field(ge=1)
    mode: Literal["mock", "real"]
    status: Literal["passed", "failed", "not_implemented", "error"]
    checks: dict[str, bool] = Field(default_factory=dict)
    detail: str
    trace_path: str | None = None
    audit_path: str | None = None


class GoldenCase(Contract):
    id: str
    question: str
    relevant_chunks: list[ChunkId] = Field(min_length=1)
