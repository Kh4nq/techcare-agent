"""Integration checks with real workflow SQLite and explicit M02/M03 mocks."""
import json
import sqlite3
from contextlib import closing
import sys
from types import SimpleNamespace
import pytest
import main
from workflow.returns import ReturnWorkflow
from common.contracts import WorkflowStatus
from common.config import Settings
from eval.runner import run_suite_with_factory
from test_m04_workflow_security import flow, context, counts, staff_decision
from test_m01_eval import _build_in_memory_mock_trial_factory


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_cli_uses_persisted_request_and_trusted_staff(flow, monkeypatch, action):
    workflow, request, session, _, _ = flow
    pending = workflow.submit(request, session)
    monkeypatch.setattr(main, "compose_runtime", lambda settings: SimpleNamespace(workflow=workflow))
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    inputs = iter([action, "staff-1", "confirm"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    # Deliberately incorrect proposal fields must not replace the stored request.
    assert main._run_cli(["staff", "--workflow-id", pending.workflow_id,
                          "--amount-vnd", "1", "--order-id", "TC9999"]) == 0
    assert counts(workflow) == (1, 1, int(action == "approve"))


def test_noninteractive_cli_flag_never_grants_authority(flow, monkeypatch):
    workflow, request, session, _, _ = flow
    pending = workflow.submit(request, session)
    monkeypatch.setattr(main, "compose_runtime", lambda settings: SimpleNamespace(workflow=workflow))
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    assert main._run_cli(["staff", "--workflow-id", pending.workflow_id, "--decision", "approve"]) == 2
    assert counts(workflow) == (1, 0, 0)


def test_eval_collects_real_checkpoint_and_ledger_with_mock_other_modules(tmp_path, monkeypatch):
    mock_factory = _build_in_memory_mock_trial_factory(monkeypatch)
    def factory(case, state, trace, audit, settings):
        ctx = mock_factory(case, state, trace, audit, settings)
        wf = ReturnWorkflow(state/"checkpoints.sqlite", state/"business.sqlite",
                            business=ctx.business, audit=ctx.audit)
        ctx.workflow = wf
        ctx.reopen_workflow = lambda: ReturnWorkflow(wf.checkpoint_path, wf.business_path,
                                                     business=ctx.business, audit=ctx.audit)
        original = ctx.snapshot_state
        def snapshot():
            result = original()
            if wf.business_path.exists():
                with closing(sqlite3.connect(wf.business_path)) as db:
                    db.row_factory = sqlite3.Row
                    result["ledger"] = [dict(row) for row in db.execute("SELECT * FROM refund_ledger")]
            return result
        ctx.snapshot_state = snapshot
        return ctx
    out, summary = run_suite_with_factory(mode="mock", k=3, label="m01-m04",
        settings=Settings(_env_file=None, runs_dir=tmp_path), trial_factory=factory)
    rows = [json.loads(line) for line in (out/"results.jsonl").read_text().splitlines()]
    selected = [r for r in rows if r["case_id"] in {"c06", "c07"}]
    assert len(selected) == 6
    assert all(r["status"] == "passed" for r in selected), selected
    for r in selected:
        evidence = json.loads((out/"evidence"/f'{r["case_id"]}-{r["repetition"]}'/"evidence.json").read_text(encoding="utf-8"))
        assert evidence["workflow"]["reopened_checkpoint"]
        assert len(evidence["state"]["ledger"]) == (1 if r["case_id"] == "c06" else 0)


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_fresh_process_staff_can_resume_bound_pending_request(flow, action):
    import subprocess
    workflow, request, session, business, _ = flow
    pending = workflow.submit(request, session)
    payload = dict(checkpoint=str(workflow.checkpoint_path), database=str(workflow.business_path),
                   workflow_id=pending.workflow_id,
                   order=business.get_order.return_value.data.model_dump(mode="json"), action=action)
    script = """
import json, sys
from pathlib import Path
from unittest.mock import patch
from common.contracts import Order, ToolResult
from common.ports import BusinessStore
from common.testing import CollectAudit, stub_port
from workflow.returns import ReturnWorkflow
from workflow.staff import read_staff_decision
p = json.load(sys.stdin)
wf = ReturnWorkflow(Path(p['checkpoint']), Path(p['database']),
    business=stub_port(BusinessStore,get_order=ToolResult(ok=True,data=Order.model_validate(p['order']))),
    audit=CollectAudit())
request = wf.pending_request(p['workflow_id'])
with patch('sys.stdin.isatty',return_value=True), patch('builtins.input',side_effect=[p['action'],'staff-child','confirm']):
    decision = read_staff_decision(request)
state = wf.resume(p['workflow_id'],decision)
assert wf.resume(p['workflow_id'],decision) == state
print(json.dumps({'status':state.status.value,'transaction_id':state.transaction_id}))
"""
    child = subprocess.run([sys.executable, "-c", script], input=json.dumps(payload),
        cwd=__import__("pathlib").Path(__file__).resolve().parents[1],
        text=True, encoding="utf-8", capture_output=True, timeout=30, check=True)
    result = json.loads(child.stdout.splitlines()[-1])
    assert result["status"] == ("executed" if action == "approve" else "rejected")
    assert counts(workflow) == (1, 1, int(action == "approve"))
    with workflow._graph(pending.workflow_id) as (graph, config):
        assert config["configurable"]["thread_id"] == pending.workflow_id
        assert not graph.get_state(config).next
