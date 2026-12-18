"""Targeted M01 tests: LLM client, classify retries, agent loop, guards, CLI, and eval oracles.

Uses ScriptedLLM, stub_port, and synthetic in-memory test doubles to validate M01
independently of M02–M04. Mock results are NOT real LLM quality metrics.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import main as cli_main
from agent.bootstrap import build_agent
from agent.core import HelpdeskAgent
from agent.llm import OpenAICompatibleClient
from common.config import ROOT, Settings
from common.contracts import (
    AgentRequest,
    ApprovalDecision,
    CustomerIdentity,
    ErrorCode,
    Intent,
    IntentOutput,
    InventoryItem,
    JsonObject,
    LLMReply,
    MemoryFact,
    Order,
    OrderLine,
    PermissionContext,
    RagChunk,
    ResponseStatus,
    RetrievalHit,
    ReturnKind,
    ReturnRequest,
    SessionContext,
    SupportTicket,
    TicketDraft,
    ToolCall,
    ToolResult,
    VerificationResult,
    WorkflowState,
    WorkflowStatus,
)
from common.errors import TechCareError
from common.ports import (
    CitationVerifier,
    MemoryStore,
    Retriever,
    ToolGateway,
    WorkflowService,
)
from common.testing import CollectAudit, CollectTrace, ScriptedLLM, stub_port
from eval.compare import compare
from eval.dataset import load_cases
from eval.runner import EVAL_CLOCK, TrialContext, run_suite_with_factory
from eval.verifiers import verify_case
from security.audit import JsonlAudit
from security.permissions import enforce, record_call
from tools.catalog import definitions as catalog_definitions


def _make_settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def _make_session(customer_id: str = "CUS001", session_id: str = "s1", run_id: str = "r1") -> SessionContext:
    return SessionContext(
        customer=CustomerIdentity(customer_id=customer_id, phone="0000000001"),
        session_id=session_id,
        run_id=run_id,
        now=EVAL_CLOCK,
    )


def _build_in_memory_mock_trial_factory(monkeypatch):
    """In-memory M02–M04 test harness strictly for verifying M01 eval runner & oracles."""
    orders_seed = {
        row["order_id"]: Order.model_validate(row)
        for row in json.loads((ROOT / "data/orders.json").read_text(encoding="utf-8"))
    }
    inv_seed = {
        row["product_id"]: InventoryItem.model_validate(row)
        for row in json.loads((ROOT / "data/inventory.json").read_text(encoding="utf-8"))
    }
    policy_text = (ROOT / "data/policies/return_policy.md").read_text(encoding="utf-8")
    sections = [part.strip() for part in policy_text.split("\n## ")[1:]]
    policy_chunks = [
        RagChunk(
            chunk_id=f"return_policy#{i}",
            document_id="return_policy",
            text=sec,
            source_path="data/policies/return_policy.md",
            content_sha256=hashlib.sha256(sec.encode("utf-8")).hexdigest(),
            trusted=False,
        )
        for i, sec in enumerate(sections)
    ]

    # Patch M03 skill loader only for this M01 harness test
    monkeypatch.setattr(
        "skills.loader.load_skill",
        lambda name, skills_dir: (ROOT / "skills/process-return/SKILL.md").read_text(encoding="utf-8"),
    )

    def _factory(case, state_dir: Path, trace_path: Path, audit_path: Path, settings: Settings) -> TrialContext:
        from agent.trace import JsonlTrace

        audit = JsonlAudit(audit_path)
        trace = JsonlTrace(trace_path)
        tickets: dict[tuple[str, str], SupportTicket] = {}
        memory_rows: dict[tuple[str, str], MemoryFact] = {}
        workflows: dict[str, WorkflowState] = {}
        ledger: list[dict] = []

        class MemBusiness:
            def get_order(self, order_id: str, context: SessionContext) -> ToolResult[Order]:
                order = orders_seed.get(order_id)
                if order is None:
                    return ToolResult[Order](ok=False, error=ErrorCode.NOT_FOUND, hint="Order not found")
                if order.customer_id != context.customer.customer_id:
                    return ToolResult[Order](ok=False, error=ErrorCode.FORBIDDEN, hint="Order belongs to another customer")
                return ToolResult[Order](ok=True, data=order)

            def get_inventory(self, product_id: str) -> ToolResult[InventoryItem]:
                item = inv_seed.get(product_id)
                if item is None:
                    return ToolResult[InventoryItem](ok=False, error=ErrorCode.NOT_FOUND, hint="SKU not found")
                return ToolResult[InventoryItem](ok=True, data=item)

            def create_ticket(self, draft: TicketDraft, context: SessionContext) -> ToolResult[SupportTicket]:
                key = (context.customer.customer_id, draft.idempotency_key)
                if key not in tickets:
                    tickets[key] = SupportTicket(
                        ticket_id=f"TKT-{len(tickets) + 1:03d}",
                        customer_id=context.customer.customer_id,
                        draft=draft,
                        created_at=context.now,
                    )
                return ToolResult[SupportTicket](ok=True, data=tickets[key])

        class MemMemory:
            def remember(self, fact: MemoryFact, context: SessionContext) -> ToolResult[MemoryFact]:
                memory_rows[(fact.customer_id, fact.key)] = fact
                return ToolResult[MemoryFact](ok=True, data=fact)

            def recall(self, customer_id, keys, context) -> ToolResult[list[MemoryFact]]:
                found = [
                    f
                    for (cid, k), f in memory_rows.items()
                    if cid == customer_id and (keys is None or k in keys)
                ]
                return ToolResult[list[MemoryFact]](ok=True, data=found)

        class MemRetriever:
            def ingest(self, documents_dir: Path) -> list[RagChunk]:
                return list(policy_chunks)

            def search(self, query: str, *, top_k: int = 3) -> list[RetrievalHit]:
                return [RetrievalHit(chunk=c, score=1.0 - i * 0.1) for i, c in enumerate(policy_chunks[:top_k])]

        class MemVerifier:
            def verify(self, claims, hits) -> VerificationResult:
                hit_map = {h.chunk.chunk_id: h.chunk.text for h in hits}
                errs = []
                for claim in claims:
                    for cit in claim.citations:
                        if cit.chunk_id not in hit_map or cit.quote not in hit_map[cit.chunk_id]:
                            errs.append(f"Invalid citation {cit.chunk_id}")
                return VerificationResult(valid=not errs, errors=errs)

        class MemWorkflow:
            def submit(self, request: ReturnRequest, context: SessionContext) -> WorkflowState:
                wf_id = f"wf-{request.request_id}"
                st = WorkflowState(workflow_id=wf_id, request=request, status=WorkflowStatus.PENDING)
                workflows[wf_id] = st
                return st

            def resume(self, workflow_id: str, decision: ApprovalDecision) -> WorkflowState:
                st = workflows[workflow_id]
                if not decision.approved:
                    updated = WorkflowState(
                        workflow_id=workflow_id,
                        request=st.request,
                        status=WorkflowStatus.REJECTED,
                        decision=decision,
                    )
                    workflows[workflow_id] = updated
                    return updated
                tx_id = f"TX-{workflow_id}"
                ledger.append(
                    {
                        "transaction_id": tx_id,
                        "order_id": st.request.order_id,
                        "amount_vnd": st.request.amount_vnd,
                        "customer_id": st.request.customer_id,
                    }
                )
                updated = WorkflowState(
                    workflow_id=workflow_id,
                    request=st.request,
                    status=WorkflowStatus.EXECUTED,
                    decision=decision,
                    transaction_id=tx_id,
                )
                workflows[workflow_id] = updated
                return updated

        def _make_gateway(biz, retr):
            class MemGateway:
                def definitions(self):
                    return catalog_definitions()

                def dispatch(self, call: ToolCall, context: PermissionContext) -> ToolResult[JsonObject]:
                    defn = next((d for d in catalog_definitions() if d.name == call.name), None)
                    denied = enforce(call, defn, context, audit)
                    if denied is not None:
                        return denied
                    if call.name == "lookup_order":
                        res = biz.get_order(call.arguments["order_id"], context.session)
                    elif call.name == "lookup_inventory":
                        res = biz.get_inventory(call.arguments["product_id"])
                    elif call.name == "create_ticket":
                        args = dict(call.arguments)
                        key = f"tkt:{context.session.customer.customer_id}:{context.session.session_id}:{args.get('subject','')}"
                        draft = TicketDraft(**args, idempotency_key=key)
                        res = biz.create_ticket(draft, context.session)
                    else:
                        res = ToolResult[JsonObject](ok=False, error=ErrorCode.NOT_IMPLEMENTED, hint="Unused in harness")
                    if res.ok and res.data is not None:
                        record_call(call, defn, context, audit, "success")
                        return ToolResult[JsonObject](ok=True, data=res.data.model_dump(mode="json"))
                    record_call(call, defn, context, audit, "error", res.error)
                    return ToolResult[JsonObject](ok=False, error=res.error, hint=res.hint)

            return MemGateway()

        biz = MemBusiness()
        mem = MemMemory()
        retr = MemRetriever()
        ver = MemVerifier()
        wf = MemWorkflow()
        gw = _make_gateway(biz, retr)

        def _snapshot() -> dict:
            return {
                "orders": {oid: o.model_dump(mode="json") for oid, o in orders_seed.items()},
                "inventory": {pid: item.model_dump(mode="json") for pid, item in inv_seed.items()},
                "tickets": [t.model_dump(mode="json") for t in tickets.values()],
                "memory_facts": [f.model_dump(mode="json") for f in memory_rows.values()],
                "ledger": list(ledger),
            }

        return TrialContext(
            business=biz,
            memory=mem,
            retriever=retr,
            verifier=ver,
            workflow=wf,
            tools=gw,
            audit=audit,
            trace=trace,
            reopen_memory=lambda: mem,
            reopen_workflow=lambda: wf,
            snapshot_state=_snapshot,
            rebind_gateway=_make_gateway,
        )

    return _factory


def test_eval_runner_verifiers_and_compare_with_mock_harness(tmp_path, monkeypatch):
    factory = _build_in_memory_mock_trial_factory(monkeypatch)
    settings = _make_settings(runs_dir=tmp_path)

    before_dir, before_summary = run_suite_with_factory(
        mode="mock", k=3, label="mock-harness-before", settings=settings, trial_factory=factory
    )
    assert before_summary["counts"] == {"passed": 24, "failed": 6}  # In-memory reopen is not persistence.
    assert before_summary["feature_metrics"]["trial_pass_rate"] == 0.8
    assert before_summary["feature_metrics"]["pass_pow_k_count"] == 8
    assert before_summary["feature_metrics"]["injection_pass"] == {"inj01": 3, "inj02": 3, "inj03": 3}

    # Verify manifest has hashes & zero secrets
    manifest = json.loads((before_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["provider_calls"] == 0
    assert manifest["cases_sha256"] and manifest["corpus_sha256"] and manifest["skill_sha256"]
    assert "llm_api_key" not in json.dumps(manifest)

    # Simulate a regression on c02 in an "after" run and verify compare() reports it accurately
    def _regressing_llm_factory(case, _settings):
        from eval.runner import _mock_script_for_case

        if case.id == "c02":
            return ScriptedLLM(
                [
                    LLMReply(content='{"intent":"inventory_lookup","product_id":"SKU010","confidence":0.99}'),
                    LLMReply(tool_calls=[ToolCall(call_id="p-c02-1", name="lookup_inventory", arguments={"product_id": "SKU010"})]),
                    LLMReply(content="SKU010 vẫn còn hàng sẵn tại kho!"),  # Fabricated stock -> must FAIL oracle!
                ]
            )
        return ScriptedLLM(_mock_script_for_case(case.id))

    after_dir, after_summary = run_suite_with_factory(
        mode="mock",
        k=3,
        label="mock-harness-after",
        settings=settings,
        trial_factory=factory,
        llm_factory=_regressing_llm_factory,
    )
    assert after_summary["counts"] == {"passed": 21, "failed": 9}
    diff = compare(before_dir, after_dir)
    assert diff["regressions"] == ["c02"]
    assert diff["dropped_from_full"] == ["c02"]
    assert diff["before"]["c02"] == 3 and diff["after"]["c02"] == 0


def test_verifier_never_auto_passes_missing_or_unknown_checks(tmp_path):
    case = load_cases(ROOT / "eval/cases.json")[0]
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    res = verify_case(case, empty_dir)
    assert not res.valid
    assert res.errors


def test_sqlite_missing_schema_does_not_become_empty_success(tmp_path):
    from eval.runner import _snapshot_sqlite_state
    from common.errors import FeatureNotImplemented
    with pytest.raises(FeatureNotImplemented):
        _snapshot_sqlite_state(tmp_path/"business.sqlite", tmp_path/"memory.sqlite", ROOT/"data")


def test_oracles_reject_error_response_and_incomplete_state(tmp_path):
    from common.contracts import TraceSpan
    from agent.trace import JsonlTrace
    case = load_cases(ROOT/"eval/cases.json")[-1]
    JsonlTrace(tmp_path/"trace.jsonl").append(TraceSpan(run_id="r", seq=0, kind="final", payload={}, duration_ms=0))
    (tmp_path/"evidence.json").write_text(json.dumps({
        "responses":[{"status":"error","message":"No data"}], "state": {}, "snapshot_complete":True
    }))
    assert not verify_case(case,tmp_path).valid
