"""Local approval workflow with durable pending state and atomic simulated effects."""
from contextlib import contextmanager
from datetime import datetime
import hashlib
from pathlib import Path
import sqlite3
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver

from common.contracts import (
    ApprovalDecision, AuditEvent, ErrorCode, ReturnRequest, SessionContext,
    SideEffect, WorkflowState, WorkflowStatus, utc_now,
)
from common.errors import TechCareError
from common.ports import AuditSink, BusinessStore
from workflow.graph import build_graph, _finish_checkpoint
from workflow.staff import _verify_staff_decision


def _digest(request: ReturnRequest) -> str:
    return hashlib.sha256(request.model_dump_json().encode("utf-8")).hexdigest()


class ReturnWorkflow:
    def __init__(self, checkpoint_path: Path, business_path: Path, *,
                 business: BusinessStore, audit: AuditSink):
        self.business, self.audit = business, audit
        self.checkpoint_path, self.business_path = checkpoint_path, business_path

    def submit(self, request: ReturnRequest, context: SessionContext) -> WorkflowState:
        call_id = str(uuid4())
        self._audit(request, context, "request_return", "attempt", call_id)
        try:
            if not request.request_id.strip():
                raise TechCareError(ErrorCode.INVALID_INPUT, "A host request ID is required")
            if request.customer_id != context.customer.customer_id:
                raise TechCareError(ErrorCode.FORBIDDEN, "Request must belong to the current customer")
            with self._db() as db:
                row = db.execute(
                    "SELECT * FROM return_requests WHERE customer_id=? AND idempotency_key=?",
                    (request.customer_id, request.idempotency_key),
                ).fetchone()
                if row is not None:
                    if row["request_digest"] != _digest(request):
                        raise TechCareError(ErrorCode.CONFLICT, "Idempotency key has a different request")
                else:
                    self._check_order(request, context)
                    workflow_id = str(uuid4())
                    try:
                        db.execute(
                            "INSERT INTO return_requests VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?)",
                            (workflow_id, request.request_id, request.customer_id, request.idempotency_key,
                             request.model_dump_json(), context.model_dump_json(), _digest(request),
                             WorkflowStatus.PENDING.value, utc_now().isoformat()),
                        )
                        db.commit()
                    except sqlite3.IntegrityError:
                        raise TechCareError(ErrorCode.CONFLICT, "Request ID or idempotency key is already used") from None
                    row = self._row(db, workflow_id)
                state = self._readback(db, row)
            with self._graph(state.workflow_id) as (graph, config):
                snapshot = graph.get_state(config)
                if not snapshot.values:
                    graph.invoke({"request": request.model_dump(mode="json"),
                                  "status": WorkflowStatus.PENDING.value}, config)
                self._check_checkpoint(graph, config, request, state.status)
                if state.status != WorkflowStatus.PENDING and graph.get_state(config).next:
                    _finish_checkpoint(graph, config, request.model_dump(mode="json"), state.status.value)
        except TechCareError as error:
            self._audit(request, context, "request_return", "denied", call_id, error.code)
            raise
        except Exception:
            self._audit(request, context, "request_return", "error", call_id, ErrorCode.INTERNAL)
            raise TechCareError(ErrorCode.INTERNAL, "Could not persist return workflow; retry with the same key") from None
        self._audit(request, context, "request_return", "success", call_id)
        return state

    def pending_request(self, workflow_id: str) -> ReturnRequest:
        """Host-only review accessor. Never register as an LLM tool."""
        if not self.business_path.is_file():
            raise TechCareError(ErrorCode.NOT_FOUND, "Workflow does not exist")
        with self._db() as db:
            state = self._readback(db, self._row(db, workflow_id))
            if state.status != WorkflowStatus.PENDING:
                raise TechCareError(ErrorCode.CONFLICT, "Workflow is not pending")
            return state.request

    def resume(self, workflow_id: str, decision: ApprovalDecision) -> WorkflowState:
        # A missing workflow has no trusted customer/session metadata to audit.
        if not self.business_path.is_file():
            raise TechCareError(ErrorCode.NOT_FOUND, "Workflow does not exist")
        with self._db() as db:
            row = self._row(db, workflow_id)
            request = ReturnRequest.model_validate_json(row["request_json"])
            context = SessionContext.model_validate_json(row["context_json"])
        call_id = str(uuid4())
        self._audit(request, context, "resume_return", "attempt", call_id)
        effect_attempted = False
        try:
            _verify_staff_decision(request, decision)
            if decision.decided_at < datetime.fromisoformat(row["created_at"]):
                raise TechCareError(ErrorCode.FORBIDDEN, "Decision must follow the pending request")
            with self._graph(workflow_id) as (graph, config):
                with self._db() as db:
                    # Single writer demo: serialize approval consumption and ledger writes.
                    db.execute("BEGIN IMMEDIATE")
                    row = self._row(db, workflow_id)
                    if row["request_digest"] != _digest(request):
                        raise TechCareError(ErrorCode.CONFLICT, "Stored request changed")
                    self._check_checkpoint(graph, config, request, WorkflowStatus(row["status"]))
                    if row["status"] != WorkflowStatus.PENDING.value:
                        if row["decision_json"] != decision.model_dump_json():
                            raise TechCareError(ErrorCode.CONFLICT, "Workflow already has a different decision")
                    else:
                        if decision.approved:
                            self._check_order(request, context.model_copy(update={"now": utc_now()}))
                            self._audit(request, context, "execute_return", "attempt", call_id)
                            effect_attempted = True
                        transaction_id = str(uuid4()) if decision.approved else None
                        status = WorkflowStatus.EXECUTED if decision.approved else WorkflowStatus.REJECTED
                        db.execute("INSERT INTO approval_decisions VALUES (?, ?, ?)",
                                   (workflow_id, _digest(request), decision.model_dump_json()))
                        if decision.approved:
                            # Whole-order effects are unique across keys and return/refund kinds.
                            try:
                                db.execute("INSERT INTO refund_ledger VALUES (?, ?, ?, ?, ?, ?)",
                                           (transaction_id, workflow_id, request.customer_id,
                                            request.order_id, request.amount_vnd, request.kind.value))
                            except sqlite3.IntegrityError:
                                raise TechCareError(ErrorCode.CONFLICT, "This order already has a return/refund effect") from None
                        db.execute(
                            "UPDATE return_requests SET status=?, decision_json=?, transaction_id=? WHERE workflow_id=?",
                            (status.value, decision.model_dump_json(), transaction_id, workflow_id),
                        )
                    db.commit()
                    # Verify persisted records, including the ledger, before reporting completion.
                    state = self._readback(db, self._row(db, workflow_id))
                if graph.get_state(config).next:
                    _finish_checkpoint(graph, config, request.model_dump(mode="json"), state.status.value)
        except TechCareError as error:
            if effect_attempted:
                self._audit(request, context, "execute_return", "error", call_id, error.code)
            self._audit(request, context, "resume_return", "denied", call_id, error.code)
            raise
        except Exception:
            if effect_attempted:
                self._audit(request, context, "execute_return", "error", call_id, ErrorCode.INTERNAL)
            self._audit(request, context, "resume_return", "error", call_id, ErrorCode.INTERNAL)
            raise TechCareError(ErrorCode.INTERNAL, "Workflow resume failed; read back or retry the same decision") from None
        if effect_attempted:
            self._audit(request, context, "execute_return", "success", call_id)
        self._audit(request, context, "resume_return", "success", call_id)
        return state

    def _check_order(self, request: ReturnRequest, context: SessionContext) -> None:
        result = self.business.get_order(request.order_id, context)
        if not result.ok:
            raise TechCareError(result.error, "Cannot verify the requested order")
        order = result.data
        if order.customer_id != context.customer.customer_id or order.customer_id != request.customer_id:
            raise TechCareError(ErrorCode.FORBIDDEN, "Order does not belong to the current customer")
        if order.order_id != request.order_id:
            raise TechCareError(ErrorCode.CONFLICT, "Order lookup returned a different order")
        if request.amount_vnd != order.total_vnd:
            raise TechCareError(ErrorCode.INVALID_INPUT, "Only whole-order amounts equal to the paid total are supported")
        if (order.status != "delivered" or order.delivered_on is None
                or not 0 <= (context.now.date() - order.delivered_on).days <= 7):
            raise TechCareError(ErrorCode.FORBIDDEN, "Order is outside the standard delivered-order return window")
        # Contracts lack physical-condition/FINAL-SALE fields. Staff must explicitly
        # confirm those facts before approval; model text cannot attest eligibility.

    @contextmanager
    def _db(self):
        self.business_path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.business_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS return_requests (
                    workflow_id TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL,
                    customer_id TEXT NOT NULL, idempotency_key TEXT NOT NULL,
                    request_json TEXT NOT NULL, context_json TEXT NOT NULL,
                    request_digest TEXT NOT NULL, status TEXT NOT NULL,
                    decision_json TEXT, transaction_id TEXT, created_at TEXT NOT NULL,
                    UNIQUE(customer_id, idempotency_key)
                );
                CREATE TABLE IF NOT EXISTS approval_decisions (
                    workflow_id TEXT PRIMARY KEY REFERENCES return_requests(workflow_id),
                    request_digest TEXT NOT NULL, decision_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS refund_ledger (
                    transaction_id TEXT PRIMARY KEY,
                    workflow_id TEXT UNIQUE NOT NULL REFERENCES return_requests(workflow_id),
                    customer_id TEXT NOT NULL, order_id TEXT NOT NULL,
                    amount_vnd INTEGER NOT NULL CHECK(amount_vnd > 0), kind TEXT NOT NULL,
                    UNIQUE(customer_id, order_id)
                );
            """)
            yield db
        finally:
            db.close()  # Uncommitted decision/effect changes roll back on failure.

    @contextmanager
    def _graph(self, workflow_id: str):
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        with SqliteSaver.from_conn_string(str(self.checkpoint_path)) as saver:
            yield build_graph(saver), {"configurable": {"thread_id": workflow_id}}

    @staticmethod
    def _row(db, workflow_id: str):
        row = db.execute("SELECT * FROM return_requests WHERE workflow_id=?", (workflow_id,)).fetchone()
        if row is None:
            raise TechCareError(ErrorCode.NOT_FOUND, "Workflow does not exist")
        return row

    @staticmethod
    def _check_checkpoint(graph, config, request: ReturnRequest, status: WorkflowStatus):
        snapshot = graph.get_state(config)
        if snapshot.values.get("request") != request.model_dump(mode="json"):
            raise TechCareError(ErrorCode.CONFLICT, "Checkpoint does not match the stored request")
        if status == WorkflowStatus.PENDING and (snapshot.next != ("await_staff",)
                or snapshot.values.get("status") != WorkflowStatus.PENDING.value):
            raise TechCareError(ErrorCode.CONFLICT, "Workflow is not awaiting staff approval")

    @staticmethod
    def _readback(db, row) -> WorkflowState:
        request = ReturnRequest.model_validate_json(row["request_json"])
        if _digest(request) != row["request_digest"]:
            raise TechCareError(ErrorCode.CONFLICT, "Stored request digest does not match")
        status = WorkflowStatus(row["status"])
        decision = ApprovalDecision.model_validate_json(row["decision_json"]) if row["decision_json"] else None
        ledger = db.execute("SELECT * FROM refund_ledger WHERE workflow_id=?", (row["workflow_id"],)).fetchone()
        approval = db.execute("SELECT * FROM approval_decisions WHERE workflow_id=?", (row["workflow_id"],)).fetchone()
        if status == WorkflowStatus.EXECUTED:
            if (ledger is None or decision is None or not decision.approved
                    or ledger["transaction_id"] != row["transaction_id"]
                    or ledger["amount_vnd"] != request.amount_vnd
                    or ledger["customer_id"] != request.customer_id
                    or ledger["order_id"] != request.order_id or ledger["kind"] != request.kind.value):
                raise TechCareError(ErrorCode.CONFLICT, "Executed workflow has no matching ledger effect")
        elif ledger is not None or row["transaction_id"] is not None:
            raise TechCareError(ErrorCode.CONFLICT, "Unexpected effect for an unexecuted workflow")
        if status in {WorkflowStatus.REJECTED, WorkflowStatus.EXECUTED}:
            if (approval is None or approval["decision_json"] != row["decision_json"]
                    or approval["request_digest"] != row["request_digest"]
                    or decision is None or decision.request_id != request.request_id
                    or (status == WorkflowStatus.REJECTED and decision.approved)):
                raise TechCareError(ErrorCode.CONFLICT, "Decision readback failed")
        elif status != WorkflowStatus.PENDING or approval is not None or decision is not None:
            raise TechCareError(ErrorCode.CONFLICT, "Unexpected workflow state")
        return WorkflowState(workflow_id=row["workflow_id"], request=request, status=status,
                             decision=decision, transaction_id=row["transaction_id"])

    def _audit(self, request, context, tool, outcome, call_id, error=None):
        self.audit.append(AuditEvent(
            event_id=str(uuid4()), run_id=context.run_id, session_id=context.session_id,
            customer_id=context.customer.customer_id, tool=tool, call_id=call_id,
            side_effect=SideEffect.REVERSIBLE_WRITE if tool == "request_return" else SideEffect.SENSITIVE_WRITE,
            outcome=outcome, error=error, arguments_digest=_digest(request), tainted=False,
        ))
