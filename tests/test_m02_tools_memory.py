"""M02 tests for tool gateway guard and SQLite business store lookups."""
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from common.config import ROOT
from common.contracts import (
    CustomerIdentity,
    ErrorCode,
    MemoryFact,
    PermissionContext,
    RagChunk,
    RetrievalHit,
    ReturnKind,
    ReturnRequest,
    SessionContext,
    SideEffect,
    TicketDraft,
    ToolCall,
    WorkflowState,
    WorkflowStatus,
)
from common.errors import FeatureNotImplemented
from common.ports import BusinessStore, Retriever, WorkflowService
from common.testing import CollectAudit, stub_port
from memory.sqlite_store import SQLiteMemoryStore
from tools.business import SQLiteBusinessStore
from tools.gateway import GuardedToolGateway


def _make_session(
    customer_id: str,
    session_id: str = "s1",
    run_id: str = "r1",
    now: datetime | None = None,
) -> SessionContext:
    kwargs = {}
    if now is not None:
        kwargs["now"] = now
    return SessionContext(
        customer=CustomerIdentity(customer_id=customer_id),
        session_id=session_id,
        run_id=run_id,
        **kwargs,
    )


def _init_store(tmp_path: Path) -> SQLiteBusinessStore:
    store = SQLiteBusinessStore(tmp_path / "business.sqlite", ROOT / "data")
    store.initialize()
    return store


def test_ticket_outside_allowlist_stops_before_store():
    audit = CollectAudit()
    gateway = GuardedToolGateway(business=stub_port(BusinessStore), retriever=stub_port(Retriever),
                                 workflow=stub_port(WorkflowService), audit=audit)
    session = _make_session("CUS001", session_id="s", run_id="r")
    context = PermissionContext(session=session, allowed_tools=frozenset({"lookup_order"}))
    result = gateway.dispatch(ToolCall(name="create_ticket", arguments={}, call_id="host-2"), context)
    assert result.error == ErrorCode.FORBIDDEN
    assert audit.events[-1].outcome == "denied"


def test_initialize_seeds_once_and_does_not_reset_existing_data(tmp_path: Path):
    store = _init_store(tmp_path)

    with closing(sqlite3.connect(store.database_path)) as connection:
        counts = (
            connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
            connection.execute("SELECT COUNT(*) FROM inventory").fetchone()[0],
            connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        )
        assert counts == (5, 10, 20)
        connection.execute(
            "UPDATE inventory SET stock = 7 WHERE product_id = 'SKU001'"
        )
        connection.commit()

    # Re-running initialize must preserve live DB changes.
    store.initialize()
    res = store.get_inventory("SKU001")
    assert res.ok and res.data is not None
    assert res.data.stock == 7


def test_get_order_returns_scoped_order_and_blocks_cross_customer_access(tmp_path: Path):
    store = _init_store(tmp_path)

    ok_result = store.get_order("TC1001", _make_session("CUS001"))
    assert ok_result.ok and ok_result.data is not None
    assert ok_result.data.order_id == "TC1001"
    assert ok_result.data.customer_id == "CUS001"
    assert ok_result.data.status == "delivered"
    assert ok_result.data.total_vnd == 590000
    assert ok_result.error is None and ok_result.hint is None

    forbidden = store.get_order("TC1001", _make_session("CUS002"))
    assert not forbidden.ok
    assert forbidden.data is None
    assert forbidden.error == ErrorCode.FORBIDDEN
    assert forbidden.hint
    assert "590000" not in forbidden.hint
    assert "delivered" not in forbidden.hint


@pytest.mark.parametrize("bad_order_id", ["BADID", "tc1001", "TC123", ""])
def test_get_order_invalid_input_wire_shape(tmp_path: Path, bad_order_id: str):
    store = _init_store(tmp_path)
    result = store.get_order(bad_order_id, _make_session("CUS001"))

    assert not result.ok
    assert result.error == ErrorCode.INVALID_INPUT
    assert set(result.model_dump(mode="json", exclude_none=True).keys()) == {"ok", "error", "hint"}


def test_get_order_not_found(tmp_path: Path):
    store = _init_store(tmp_path)
    result = store.get_order("TC9999", _make_session("CUS001"))

    assert not result.ok
    assert result.error == ErrorCode.NOT_FOUND
    assert result.hint


def test_get_inventory_handles_in_stock_zero_stock_and_errors(tmp_path: Path):
    store = _init_store(tmp_path)

    in_stock = store.get_inventory("SKU001")
    assert in_stock.ok and in_stock.data is not None
    assert in_stock.data.stock == 3
    assert in_stock.data.price_vnd == 590000

    zero_stock = store.get_inventory("SKU010")
    assert zero_stock.ok and zero_stock.data is not None
    assert zero_stock.data.stock == 0

    not_found = store.get_inventory("SKU999")
    assert not not_found.ok
    assert not_found.error == ErrorCode.NOT_FOUND
    assert not_found.hint

    invalid = store.get_inventory("sku001")
    assert not invalid.ok
    assert invalid.error == ErrorCode.INVALID_INPUT
    assert set(invalid.model_dump(mode="json", exclude_none=True).keys()) == {"ok", "error", "hint"}


def test_lookups_on_uninitialized_db_return_safe_internal_error(tmp_path: Path):
    store = SQLiteBusinessStore(tmp_path / "missing.sqlite", ROOT / "data")

    order_res = store.get_order("TC1001", _make_session("CUS001"))
    inv_res = store.get_inventory("SKU001")

    assert not order_res.ok and order_res.error == ErrorCode.INTERNAL
    assert not inv_res.ok and inv_res.error == ErrorCode.INTERNAL


def _make_fact(
    customer_id: str,
    key: str,
    value: str,
    *,
    source: str = "untrusted-model-claim",
    source_session_id: str = "spoofed-session",
    updated_at: datetime | None = None,
) -> MemoryFact:
    return MemoryFact(
        customer_id=customer_id,
        key=key,
        value=value,
        source=source,
        source_session_id=source_session_id,
        updated_at=updated_at or datetime(2020, 1, 1, tzinfo=timezone.utc),
    )


def test_memory_remember_and_recall_persists_across_instances_and_subprocess(tmp_path: Path):
    db_path = tmp_path / "memory.sqlite"
    audit = CollectAudit()
    t1 = datetime(2026, 12, 18, 9, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 18, 10, 0, 0, tzinfo=timezone.utc)

    store = SQLiteMemoryStore(db_path, audit=audit)
    store.initialize()

    write_res = store.remember(
        _make_fact("CUS001", "preferred_connection", "Bluetooth"),
        _make_session("CUS001", session_id="memory-1", run_id="run-1", now=t1),
    )
    assert write_res.ok and write_res.data is not None
    assert write_res.data.source == "host_session:memory-1"
    assert write_res.data.source_session_id == "memory-1"
    assert write_res.data.updated_at == t1

    assert [event.outcome for event in audit.events] == ["attempt", "success"]
    assert all(event.tool == "remember_fact" for event in audit.events)
    assert all(event.side_effect == SideEffect.REVERSIBLE_WRITE for event in audit.events)
    assert all(len(event.arguments_digest) == 64 for event in audit.events)
    assert all("Bluetooth" not in event.model_dump_json() for event in audit.events)

    # Reopen via a new instance in session 2.
    reopened = SQLiteMemoryStore(db_path, audit=CollectAudit())
    recalled = reopened.recall(
        "CUS001",
        None,
        _make_session("CUS001", session_id="memory-2", run_id="run-2", now=t2),
    )
    assert recalled.ok and recalled.data is not None
    assert len(recalled.data) == 1
    assert recalled.data[0].value == "Bluetooth"
    assert recalled.data[0].source_session_id == "memory-1"
    assert recalled.data[0].updated_at == t1

    # Verify persistence across a brand-new Python process.
    code = (
        "import json; from pathlib import Path; "
        "from common.contracts import CustomerIdentity, SessionContext; "
        "from common.testing import CollectAudit; "
        "from memory.sqlite_store import SQLiteMemoryStore; "
        f"s = SQLiteMemoryStore(Path({str(db_path)!r}), audit=CollectAudit()); "
        "ctx = SessionContext(customer=CustomerIdentity(customer_id='CUS001'), session_id='memory-2', run_id='r-sub'); "
        "res = s.recall('CUS001', ['preferred_connection'], ctx); "
        "print(json.dumps(res.model_dump(mode='json', exclude_none=True)))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["data"][0]["value"] == "Bluetooth"
    assert payload["data"][0]["source"] == "host_session:memory-1"


def test_memory_older_fact_does_not_overwrite_newer_fact(tmp_path: Path):
    store = SQLiteMemoryStore(tmp_path / "memory.sqlite", audit=CollectAudit())
    store.initialize()

    t_old = datetime(2026, 12, 18, 8, 0, 0, tzinfo=timezone.utc)
    t_new = datetime(2026, 12, 18, 9, 0, 0, tzinfo=timezone.utc)
    t_newest = datetime(2026, 12, 18, 10, 0, 0, tzinfo=timezone.utc)

    store.remember(
        _make_fact("CUS001", "preferred_connection", "USB-C"),
        _make_session("CUS001", session_id="s-new", now=t_new),
    )
    stale_res = store.remember(
        _make_fact("CUS001", "preferred_connection", "HDMI"),
        _make_session("CUS001", session_id="s-old", now=t_old),
    )
    assert stale_res.ok and stale_res.data is not None
    assert stale_res.data.value == "USB-C"
    assert stale_res.data.updated_at == t_new

    fresh_res = store.remember(
        _make_fact("CUS001", "preferred_connection", "Bluetooth"),
        _make_session("CUS001", session_id="s-newest", now=t_newest),
    )
    assert fresh_res.ok and fresh_res.data is not None
    assert fresh_res.data.value == "Bluetooth"
    assert fresh_res.data.source_session_id == "s-newest"


def test_memory_enforces_customer_isolation_and_audits_denied_writes(tmp_path: Path):
    audit = CollectAudit()
    store = SQLiteMemoryStore(tmp_path / "memory.sqlite", audit=audit)
    store.initialize()

    store.remember(
        _make_fact("CUS001", "preferred_connection", "USB-C"),
        _make_session("CUS001", session_id="s1"),
    )

    cross_recall = store.recall("CUS001", None, _make_session("CUS002", session_id="s2"))
    assert not cross_recall.ok
    assert cross_recall.error == ErrorCode.FORBIDDEN
    assert cross_recall.hint

    own_recall = store.recall("CUS002", None, _make_session("CUS002", session_id="s2"))
    assert own_recall.ok and own_recall.data == []

    cross_write = store.remember(
        _make_fact("CUS001", "preferred_connection", "POISONED"),
        _make_session("CUS002", session_id="s2"),
    )
    assert not cross_write.ok
    assert cross_write.error == ErrorCode.FORBIDDEN
    assert audit.events[-1].outcome == "denied"
    assert audit.events[-1].error == ErrorCode.FORBIDDEN

    verify = store.recall("CUS001", None, _make_session("CUS001", session_id="s1"))
    assert verify.ok and verify.data is not None
    assert verify.data[0].value == "USB-C"


def test_memory_audit_failure_blocks_database_write(tmp_path: Path):
    class BrokenAudit:
        def append(self, event) -> None:
            raise OSError("simulated disk full")

    db_path = tmp_path / "memory.sqlite"
    store = SQLiteMemoryStore(db_path, audit=BrokenAudit())
    store.initialize()

    with pytest.raises(OSError, match="simulated disk full"):
        store.remember(
            _make_fact("CUS001", "preferred_connection", "Bluetooth"),
            _make_session("CUS001", session_id="s1"),
        )

    reader = SQLiteMemoryStore(db_path, audit=CollectAudit())
    recalled = reader.recall("CUS001", None, _make_session("CUS001", session_id="s1"))
    assert recalled.ok and recalled.data == []


def test_memory_key_filtering_and_uninitialized_db(tmp_path: Path):
    db_path = tmp_path / "memory.sqlite"
    store = SQLiteMemoryStore(db_path, audit=CollectAudit())
    store.initialize()

    store.remember(_make_fact("CUS001", "k1", "v1"), _make_session("CUS001", session_id="s1"))
    store.remember(_make_fact("CUS001", "k2", "v2"), _make_session("CUS001", session_id="s1"))

    filtered = store.recall("CUS001", ["k2"], _make_session("CUS001", session_id="s1"))
    assert filtered.ok and filtered.data is not None
    assert [fact.key for fact in filtered.data] == ["k2"]

    empty_filter = store.recall("CUS001", [], _make_session("CUS001", session_id="s1"))
    assert empty_filter.ok and empty_filter.data == []

    bad_filter = store.recall("CUS001", [""], _make_session("CUS001", session_id="s1"))
    assert not bad_filter.ok and bad_filter.error == ErrorCode.INVALID_INPUT

    missing_store = SQLiteMemoryStore(tmp_path / "uninitialized.sqlite", audit=CollectAudit())
    missing_recall = missing_store.recall("CUS001", None, _make_session("CUS001", session_id="s1"))
    assert not missing_recall.ok and missing_recall.error == ErrorCode.INTERNAL
    missing_write = missing_store.remember(
        _make_fact("CUS001", "k1", "v1"), _make_session("CUS001", session_id="s1")
    )
    assert not missing_write.ok and missing_write.error == ErrorCode.INTERNAL


def _ticket_count(database_path: Path) -> int:
    with closing(sqlite3.connect(database_path)) as connection:
        return connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]


def test_create_ticket_persists_with_and_without_order_id(tmp_path: Path):
    store = _init_store(tmp_path)
    t1 = datetime(2026, 12, 18, 9, 0, 0, tzinfo=timezone.utc)
    ctx = _make_session("CUS001", session_id="s-c04", now=t1)

    with_order = store.create_ticket(
        TicketDraft(
            subject="Delayed shipping",
            description="Please check delivery status for TC1001.",
            order_id="TC1001",
            idempotency_key="key-order-1",
        ),
        ctx,
    )
    assert with_order.ok and with_order.data is not None
    assert with_order.data.customer_id == "CUS001"
    assert with_order.data.draft.order_id == "TC1001"
    assert with_order.data.status == "open"
    assert with_order.data.created_at == t1

    without_order = store.create_ticket(
        TicketDraft(
            subject="General question",
            description="Need help choosing a USB-C hub.",
            order_id=None,
            idempotency_key="key-general-1",
        ),
        ctx,
    )
    assert without_order.ok and without_order.data is not None
    assert without_order.data.draft.order_id is None
    assert _ticket_count(store.database_path) == 2

    # Reopening the store and retrying returns the persisted ticket.
    reopened = SQLiteBusinessStore(store.database_path, ROOT / "data")
    replayed = reopened.create_ticket(
        TicketDraft(
            subject="Delayed shipping",
            description="Please check delivery status for TC1001.",
            order_id="TC1001",
            idempotency_key="key-order-1",
        ),
        ctx,
    )
    assert replayed.ok and replayed.data is not None
    assert replayed.data.ticket_id == with_order.data.ticket_id
    assert _ticket_count(store.database_path) == 2


def test_create_ticket_idempotency_and_payload_conflict(tmp_path: Path):
    store = _init_store(tmp_path)
    ctx = _make_session("CUS001", session_id="s-c04")
    draft = TicketDraft(
        subject="Shipping delay",
        description="TC1001 has not arrived yet.",
        order_id="TC1001",
        idempotency_key="idem-c04",
    )

    first = store.create_ticket(draft, ctx)
    retry = store.create_ticket(draft, ctx)
    assert first.ok and first.data is not None
    assert retry.ok and retry.data is not None
    assert retry.data.ticket_id == first.data.ticket_id
    assert _ticket_count(store.database_path) == 1

    # Same key with different payload must return conflict and preserve original row.
    conflict = store.create_ticket(
        TicketDraft(
            subject="Different subject",
            description="TC1001 has not arrived yet.",
            order_id="TC1001",
            idempotency_key="idem-c04",
        ),
        ctx,
    )
    assert not conflict.ok
    assert conflict.data is None
    assert conflict.error == ErrorCode.CONFLICT
    assert set(conflict.model_dump(mode="json", exclude_none=True).keys()) == {"ok", "error", "hint"}
    assert _ticket_count(store.database_path) == 1

    # Another customer may safely use the same idempotency key string.
    other_customer = store.create_ticket(
        TicketDraft(
            subject="Different customer ticket",
            description="Question about TC1002.",
            order_id="TC1002",
            idempotency_key="idem-c04",
        ),
        _make_session("CUS002", session_id="s-c04-b"),
    )
    assert other_customer.ok and other_customer.data is not None
    assert other_customer.data.ticket_id != first.data.ticket_id
    assert _ticket_count(store.database_path) == 2


def test_create_ticket_validates_ownership_existence_blank_fields_and_db(tmp_path: Path):
    store = _init_store(tmp_path)

    forbidden = store.create_ticket(
        TicketDraft(
            subject="Wrong owner",
            description="Trying to attach another customer's order.",
            order_id="TC1001",
            idempotency_key="k-forbidden",
        ),
        _make_session("CUS002"),
    )
    assert not forbidden.ok and forbidden.error == ErrorCode.FORBIDDEN
    assert forbidden.hint

    not_found = store.create_ticket(
        TicketDraft(
            subject="Missing order",
            description="Unknown order reference.",
            order_id="TC9999",
            idempotency_key="k-missing",
        ),
        _make_session("CUS001"),
    )
    assert not not_found.ok and not_found.error == ErrorCode.NOT_FOUND
    assert not_found.hint

    blank = store.create_ticket(
        TicketDraft(
            subject="   ",
            description="Valid body",
            order_id=None,
            idempotency_key="k-blank",
        ),
        _make_session("CUS001"),
    )
    assert not blank.ok and blank.error == ErrorCode.INVALID_INPUT
    assert _ticket_count(store.database_path) == 0

    uninitialized = SQLiteBusinessStore(tmp_path / "missing.sqlite", ROOT / "data")
    err = uninitialized.create_ticket(
        TicketDraft(
            subject="Test",
            description="Uninitialized DB test.",
            order_id=None,
            idempotency_key="k-uninit",
        ),
        _make_session("CUS001"),
    )
    assert not err.ok and err.error == ErrorCode.INTERNAL


def test_gateway_dispatches_lookup_order_and_inventory_with_audit_pairs(tmp_path: Path):
    store = _init_store(tmp_path)
    audit = CollectAudit()
    gateway = GuardedToolGateway(
        business=store,
        retriever=stub_port(Retriever),
        workflow=stub_port(WorkflowService),
        audit=audit,
    )
    session = _make_session("CUS001", session_id="s-gw", run_id="r-gw")
    perms = PermissionContext(
        session=session,
        allowed_tools=frozenset({"lookup_order", "lookup_inventory"}),
    )

    order_ok = gateway.dispatch(
        ToolCall(call_id="c-order-1", name="lookup_order", arguments={"order_id": "TC1001"}),
        perms,
    )
    assert order_ok.ok and order_ok.data is not None
    assert order_ok.data["status"] == "delivered"
    assert order_ok.data["total_vnd"] == 590000

    order_forbidden = gateway.dispatch(
        ToolCall(call_id="c-order-2", name="lookup_order", arguments={"order_id": "TC1002"}),
        perms,
    )
    assert not order_forbidden.ok and order_forbidden.error == ErrorCode.FORBIDDEN

    inv_zero = gateway.dispatch(
        ToolCall(call_id="c-inv-1", name="lookup_inventory", arguments={"product_id": "SKU010"}),
        perms,
    )
    assert inv_zero.ok and inv_zero.data is not None
    assert inv_zero.data["stock"] == 0

    assert [(e.call_id, e.outcome) for e in audit.events] == [
        ("c-order-1", "attempt"),
        ("c-order-1", "success"),
        ("c-order-2", "attempt"),
        ("c-order-2", "error"),
        ("c-inv-1", "attempt"),
        ("c-inv-1", "success"),
    ]


def test_gateway_search_policy_caps_top_k_at_three():
    digest = "a" * 64
    hits = [
        RetrievalHit(
            chunk=RagChunk(
                chunk_id=f"return_policy#{i}",
                document_id="return_policy",
                text=f"Policy chunk {i}",
                source_path="data/policies/return_policy.md",
                content_sha256=digest,
                trusted=False,
            ),
            score=1.0 - i * 0.1,
        )
        for i in range(4)
    ]
    retriever = stub_port(Retriever, search=hits)
    audit = CollectAudit()
    gateway = GuardedToolGateway(
        business=stub_port(BusinessStore),
        retriever=retriever,
        workflow=stub_port(WorkflowService),
        audit=audit,
    )
    perms = PermissionContext(
        session=_make_session("CUS001"),
        allowed_tools=frozenset({"search_policy"}),
    )

    result = gateway.dispatch(
        ToolCall(call_id="c-rag-1", name="search_policy", arguments={"query": "return deadline"}),
        perms,
    )
    assert result.ok and result.data is not None
    assert result.data["count"] == 3
    assert len(result.data["hits"]) == 3
    retriever.search.assert_called_once_with("return deadline", top_k=3)
    assert [(e.call_id, e.outcome) for e in audit.events] == [
        ("c-rag-1", "attempt"),
        ("c-rag-1", "success"),
    ]


def test_gateway_create_ticket_binds_idempotency_key_and_rejects_injected_fields(tmp_path: Path):
    store = _init_store(tmp_path)
    audit = CollectAudit()
    gateway = GuardedToolGateway(
        business=store,
        retriever=stub_port(Retriever),
        workflow=stub_port(WorkflowService),
        audit=audit,
    )
    session = _make_session("CUS001", session_id="s-c04", run_id="r-c04")
    perms = PermissionContext(session=session, allowed_tools=frozenset({"create_ticket"}))

    # LLM attempting to supply host-managed idempotency_key must be rejected.
    injected = gateway.dispatch(
        ToolCall(
            call_id="c-bad",
            name="create_ticket",
            arguments={
                "subject": "Delay",
                "description": "Order is late.",
                "idempotency_key": "llm-spoofed-key",
            },
        ),
        perms,
    )
    assert not injected.ok and injected.error == ErrorCode.INVALID_INPUT
    assert _ticket_count(store.database_path) == 0

    # Tainted context must block reversible writes before hitting the store.
    tainted = gateway.dispatch(
        ToolCall(
            call_id="c-taint",
            name="create_ticket",
            arguments={"subject": "Delay", "description": "Order is late."},
        ),
        PermissionContext(session=session, allowed_tools=frozenset({"create_ticket"}), tainted=True),
    )
    assert not tainted.ok and tainted.error == ErrorCode.FORBIDDEN
    assert _ticket_count(store.database_path) == 0

    # Retry with the same payload in the same session/run produces strictly one ticket row.
    args = {"subject": "Delay", "description": "TC1001 delayed.", "order_id": "TC1001"}
    first = gateway.dispatch(ToolCall(call_id="c-tkt-1", name="create_ticket", arguments=args), perms)
    second = gateway.dispatch(ToolCall(call_id="c-tkt-2", name="create_ticket", arguments=args), perms)
    assert first.ok and first.data is not None
    assert second.ok and second.data is not None
    assert second.data["ticket_id"] == first.data["ticket_id"]
    assert _ticket_count(store.database_path) == 1


def test_gateway_request_return_uses_host_order_amount_and_blocks_spoofed_fields(tmp_path: Path):
    store = _init_store(tmp_path)
    captured_requests: list[ReturnRequest] = []

    class _FakeWorkflow:
        def submit(self, request: ReturnRequest, context: SessionContext) -> WorkflowState:
            captured_requests.append(request)
            return WorkflowState(
                workflow_id="wf-1",
                request=request,
                status=WorkflowStatus.PENDING,
            )

        def resume(self, workflow_id: str, decision):
            raise AssertionError("Gateway must never call workflow.resume")

    audit = CollectAudit()
    gateway = GuardedToolGateway(
        business=store,
        retriever=stub_port(Retriever),
        workflow=_FakeWorkflow(),
        audit=audit,
    )
    perms_cus1 = PermissionContext(
        session=_make_session("CUS001", session_id="s-ret", run_id="r-ret"),
        allowed_tools=frozenset({"request_return"}),
    )

    spoofed = gateway.dispatch(
        ToolCall(
            call_id="c-spoof",
            name="request_return",
            arguments={
                "order_id": "TC1001",
                "kind": "refund",
                "reason": "Defective",
                "amount_vnd": 9999999,
                "approved": True,
            },
        ),
        perms_cus1,
    )
    assert not spoofed.ok and spoofed.error == ErrorCode.INVALID_INPUT
    assert captured_requests == []

    # Cross-customer order must fail before calling workflow.submit.
    perms_cus2 = PermissionContext(
        session=_make_session("CUS002", session_id="s-ret-2", run_id="r-ret-2"),
        allowed_tools=frozenset({"request_return"}),
    )
    cross = gateway.dispatch(
        ToolCall(
            call_id="c-cross",
            name="request_return",
            arguments={"order_id": "TC1001", "kind": "refund", "reason": "Defective"},
        ),
        perms_cus2,
    )
    assert not cross.ok and cross.error == ErrorCode.FORBIDDEN
    assert captured_requests == []

    pending = gateway.dispatch(
        ToolCall(
            call_id="c-ret-1",
            name="request_return",
            arguments={"order_id": "TC1001", "kind": "refund", "reason": "Defective keyboard"},
        ),
        perms_cus1,
    )
    assert pending.ok and pending.data is not None
    assert pending.data["status"] == WorkflowStatus.PENDING.value
    assert len(captured_requests) == 1
    assert captured_requests[0].customer_id == "CUS001"
    assert captured_requests[0].amount_vnd == 590000
    assert captured_requests[0].kind == ReturnKind.REFUND


@pytest.mark.parametrize(
    ("exc", "expected_code"),
    [
        (TimeoutError("db timeout"), ErrorCode.TIMEOUT),
        (FeatureNotImplemented("TODO-M04-SUBMIT"), ErrorCode.NOT_IMPLEMENTED),
        (RuntimeError("secret-provider-detail"), ErrorCode.INTERNAL),
    ],
)
def test_gateway_maps_exceptions_safely_without_leaking_secrets(exc: Exception, expected_code: ErrorCode):
    business = stub_port(BusinessStore)
    business.get_inventory.side_effect = exc
    audit = CollectAudit()
    gateway = GuardedToolGateway(
        business=business,
        retriever=stub_port(Retriever),
        workflow=stub_port(WorkflowService),
        audit=audit,
    )
    perms = PermissionContext(
        session=_make_session("CUS001"),
        allowed_tools=frozenset({"lookup_inventory"}),
    )

    result = gateway.dispatch(
        ToolCall(call_id="c-err", name="lookup_inventory", arguments={"product_id": "SKU001"}),
        perms,
    )
    assert not result.ok
    assert result.error == expected_code
    assert result.hint
    assert "secret-provider-detail" not in result.hint
    assert [(e.call_id, e.outcome) for e in audit.events] == [
        ("c-err", "attempt"),
        ("c-err", "error"),
    ]


def test_memory_subsecond_ordering_and_blank_key_rejection(tmp_path: Path):
    audit = CollectAudit()
    store = SQLiteMemoryStore(tmp_path / "memory.sqlite", audit=audit)
    store.initialize()

    t_first = datetime(2026, 12, 18, 9, 0, 0, 0, tzinfo=timezone.utc)
    t_later = datetime(2026, 12, 18, 9, 0, 0, 500000, tzinfo=timezone.utc)

    store.remember(
        _make_fact("CUS001", "preferred_connection", "Bluetooth"),
        _make_session("CUS001", session_id="s-later", now=t_later),
    )
    older = store.remember(
        _make_fact("CUS001", "preferred_connection", "USB-C"),
        _make_session("CUS001", session_id="s-earlier", now=t_first),
    )
    assert older.ok and older.data is not None
    assert older.data.value == "Bluetooth"
    assert older.data.updated_at == t_later

    blank_key = store.remember(
        _make_fact("CUS001", "   ", "value"),
        _make_session("CUS001", session_id="s-blank", now=t_later),
    )
    assert not blank_key.ok and blank_key.error == ErrorCode.INVALID_INPUT
    assert audit.events[-1].outcome == "denied"
    assert audit.events[-1].error == ErrorCode.INVALID_INPUT

    ws_filter = store.recall("CUS001", ["   "], _make_session("CUS001", session_id="s-later"))
    assert not ws_filter.ok and ws_filter.error == ErrorCode.INVALID_INPUT


def test_gateway_rejects_blank_text_inputs_and_unsafe_workflow_statuses(tmp_path: Path):
    store = _init_store(tmp_path)
    retriever = stub_port(Retriever)
    workflow = stub_port(WorkflowService)
    audit = CollectAudit()
    gateway = GuardedToolGateway(
        business=store,
        retriever=retriever,
        workflow=workflow,
        audit=audit,
    )
    session = _make_session("CUS001", session_id="s-hard", run_id="r-hard")
    perms = PermissionContext(
        session=session,
        allowed_tools=frozenset({"search_policy", "create_ticket", "request_return"}),
    )

    blank_query = gateway.dispatch(
        ToolCall(call_id="c-bq", name="search_policy", arguments={"query": "   "}),
        perms,
    )
    assert not blank_query.ok and blank_query.error == ErrorCode.INVALID_INPUT
    retriever.search.assert_not_called()

    blank_ticket = gateway.dispatch(
        ToolCall(call_id="c-bt", name="create_ticket", arguments={"subject": " ", "description": "Valid"}),
        perms,
    )
    assert not blank_ticket.ok and blank_ticket.error == ErrorCode.INVALID_INPUT

    blank_reason = gateway.dispatch(
        ToolCall(
            call_id="c-br",
            name="request_return",
            arguments={"order_id": "TC1001", "kind": "refund", "reason": "   "},
        ),
        perms,
    )
    assert not blank_reason.ok and blank_reason.error == ErrorCode.INVALID_INPUT
    workflow.submit.assert_not_called()

    for bad_status, expected_code in [
        (WorkflowStatus.APPROVED, ErrorCode.FORBIDDEN),
        (WorkflowStatus.EXECUTED, ErrorCode.FORBIDDEN),
        (WorkflowStatus.ERROR, ErrorCode.INTERNAL),
    ]:
        class _BadWorkflow:
            def submit(self, request: ReturnRequest, context: SessionContext) -> WorkflowState:
                return WorkflowState(workflow_id="wf-bad", request=request, status=bad_status)

            def resume(self, workflow_id: str, decision):
                raise AssertionError("Gateway must never call workflow.resume")

        bad_gateway = GuardedToolGateway(
            business=store,
            retriever=stub_port(Retriever),
            workflow=_BadWorkflow(),
            audit=CollectAudit(),
        )
        res = bad_gateway.dispatch(
            ToolCall(
                call_id=f"c-{bad_status.value}",
                name="request_return",
                arguments={"order_id": "TC1001", "kind": "refund", "reason": "Defective"},
            ),
            perms,
        )
        assert not res.ok and res.error == expected_code
