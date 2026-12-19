"""M02 tests for tool gateway guard and SQLite business store lookups."""
from contextlib import closing
from pathlib import Path
import sqlite3

import pytest

from common.config import ROOT
from common.contracts import CustomerIdentity, ErrorCode, PermissionContext, SessionContext, ToolCall
from common.ports import BusinessStore, Retriever, WorkflowService
from common.testing import CollectAudit, stub_port
from tools.business import SQLiteBusinessStore
from tools.gateway import GuardedToolGateway


def _make_session(customer_id: str, session_id: str = "s1", run_id: str = "r1") -> SessionContext:
    return SessionContext(
        customer=CustomerIdentity(customer_id=customer_id),
        session_id=session_id,
        run_id=run_id,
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
