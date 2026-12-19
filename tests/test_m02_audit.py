"""Real M01/M02/M04 SQLite integration. M03 remains an explicit mock."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
import json
import sqlite3
import sys
import subprocess
import pytest
from agent.bootstrap import compose_runtime
from common.config import ROOT, Settings
from common.contracts import (CustomerIdentity, SessionContext, ToolCall, PermissionContext,
                              TicketDraft, MemoryFact, ErrorCode, utc_now, ToolResult)
from common.errors import TechCareError
from common.testing import CollectAudit, stub_port
from common.ports import Retriever, WorkflowService
from tools.business import SQLiteBusinessStore
from tools.gateway import GuardedToolGateway
from memory.sqlite_store import SQLiteMemoryStore
from workflow.returns import ReturnWorkflow
from eval.runner import TrialContext, _snapshot_sqlite_state, run_suite_with_factory
from test_m01_eval import _build_in_memory_mock_trial_factory


def session():
    return SessionContext(customer=CustomerIdentity(customer_id="CUS001"),session_id="shared",run_id="operation")


def test_concurrent_initialize_never_resets_or_duplicates(tmp_path):
    db = tmp_path/"business.sqlite"
    def init(_):
        store=SQLiteBusinessStore(db, ROOT/"data")
        store.initialize()
        return store.get_order("TC1001", session()).ok
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert all(pool.map(init, range(8)))
    with closing(sqlite3.connect(db)) as c:
        assert c.execute("SELECT count(*) FROM orders").fetchone()[0] == 20


def test_concurrent_tickets_one_row_and_gateway_payload_conflict(tmp_path):
    store=SQLiteBusinessStore(tmp_path/"business.sqlite", ROOT/"data")
    store.initialize()
    gateway=GuardedToolGateway(business=store, retriever=stub_port(Retriever),
                              workflow=stub_port(WorkflowService),audit=CollectAudit())
    ctx=PermissionContext(session=session(),allowed_tools=frozenset({"create_ticket"}))
    args={"subject":"Delay","description":"Check shipment","order_id":"TC1001"}
    def call(i):
        return gateway.dispatch(ToolCall(call_id=str(i),name="create_ticket",arguments=args),ctx)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(call,range(8)))
    assert all(r.ok for r in results)
    assert len({r.data["ticket_id"] for r in results}) == 1
    changed=gateway.dispatch(ToolCall(call_id="changed",name="create_ticket",
        arguments={**args,"description":"Different payload"}),ctx)
    assert changed.error == ErrorCode.CONFLICT


def test_concurrent_memory_keeps_latest_and_survives_new_process(tmp_path):
    path=tmp_path/"memory.sqlite"
    store=SQLiteMemoryStore(path,audit=CollectAudit());store.initialize()
    ctx=session();base=ctx.now
    def write(i):
        context=ctx.model_copy(update={"now":base+timedelta(seconds=i)})
        fact=MemoryFact(customer_id="CUS001",key="connection",value=str(i),source="claimed",
            source_session_id="fake",updated_at=context.now)
        return store.remember(fact,context)
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert all(r.ok for r in pool.map(write,range(8)))
    script = """
import sys
from pathlib import Path
from common.testing import CollectAudit
from common.contracts import SessionContext,CustomerIdentity
from memory.sqlite_store import SQLiteMemoryStore
s=SQLiteMemoryStore(Path(sys.argv[1]),audit=CollectAudit())
ctx=SessionContext(customer=CustomerIdentity(customer_id='CUS001'),session_id='new',run_id='new')
fact=s.recall('CUS001',None,ctx).data[0]
assert fact.value=='7' and fact.source_session_id=='shared' and fact.source=='host_session:shared'
print('persistent')
"""
    child=subprocess.run([sys.executable,"-c",script,str(path)],cwd=ROOT,text=True,capture_output=True,timeout=30)
    assert child.returncode == 0,child.stderr


def test_gateway_sanitizes_domain_exception(tmp_path):
    business=stub_port(__import__("common.ports",fromlist=["BusinessStore"]).BusinessStore)
    business.get_inventory.side_effect=TechCareError(ErrorCode.INTERNAL,"sk-sensitive-example")
    gateway=GuardedToolGateway(business=business,retriever=stub_port(Retriever),
                              workflow=stub_port(WorkflowService),audit=CollectAudit())
    result=gateway.dispatch(ToolCall(name="lookup_inventory",call_id="x",arguments={"product_id":"SKU001"}),
        PermissionContext(session=session(),allowed_tools=frozenset({"lookup_inventory"})))
    assert not result.ok and "sk-sensitive" not in result.hint




def test_memory_filter_must_be_list(tmp_path):
    store=SQLiteMemoryStore(tmp_path/"memory.sqlite",audit=CollectAudit())
    store.initialize()
    assert store.recall("CUS001","connection",session()).error == ErrorCode.INVALID_INPUT
