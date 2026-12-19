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


def test_all_cases_real_sqlite_and_mock_m03(tmp_path,monkeypatch):
    m03_factory=_build_in_memory_mock_trial_factory(monkeypatch)
    def factory(case,state,trace,audit,settings):
        mocks=m03_factory(case,state,trace,audit,settings)
        runtime=compose_runtime(settings,state_dir=state,trace_path=trace,audit_path=audit,
            retriever=mocks.retriever,verifier=mocks.verifier)
        def initialize():
            runtime.retriever.ingest(ROOT/"data/policies")
            with runtime.workflow._db():
                pass
        def gateway(b,r):
            return GuardedToolGateway(business=b,retriever=r,workflow=runtime.workflow,audit=runtime.audit)
        return TrialContext(business=runtime.business,memory=runtime.memory,
            retriever=runtime.retriever,verifier=runtime.verifier,workflow=runtime.workflow,tools=runtime.tools,
            audit=runtime.audit,trace=runtime.trace,
            reopen_memory=lambda:SQLiteMemoryStore(state/"memory.sqlite",audit=runtime.audit),
            reopen_workflow=lambda:ReturnWorkflow(state/"checkpoints.sqlite",state/"business.sqlite",
                business=runtime.business,audit=runtime.audit),
            snapshot_state=lambda:_snapshot_sqlite_state(state/"business.sqlite",state/"memory.sqlite",ROOT/"data"),
            initialize=initialize,rebind_gateway=gateway)
    out,summary=run_suite_with_factory(mode="mock",k=3,label="real-sqlite-mock-m03",
        settings=Settings(_env_file=None,runs_dir=tmp_path),trial_factory=factory)
    rows=[json.loads(l) for l in (out/"results.jsonl").read_text().splitlines()]
    assert summary["counts"] == {"passed":30}, [(r["case_id"],r["detail"]) for r in rows if r["status"]!="passed"]
    assert json.loads((out/"manifest.json").read_text())["provider_calls"] == 0
