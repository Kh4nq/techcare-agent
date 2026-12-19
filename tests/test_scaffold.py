"""Only scaffold evidence; these tests do not certify mandatory business features."""
import importlib
import json
import pkgutil
from pathlib import Path
import pytest
from pydantic import ValidationError

from common.config import ROOT, Settings
from common.contracts import (
    AgentRequest, ApprovalDecision, CustomerIdentity, ErrorCode, LLMReply, MemoryFact,
    PermissionContext, SessionContext, SideEffect, ToolCall, ToolDefinition, ToolResult,
)
from common.errors import FeatureNotImplemented, TechCareError
from common.testing import CollectAudit, ScriptedLLM
from eval.compare import compare
from eval.dataset import load_cases
from eval.runner import run_suite
from security.audit import JsonlAudit
from security.permissions import enforce
from tools.catalog import definitions
from tools.fixtures import validate_fixtures


@pytest.fixture
def session():
    return SessionContext(customer=CustomerIdentity(customer_id="CUS001"), session_id="test", run_id="test-run")


def test_every_module_imports_without_provider():
    for name in ["common", "agent", "tools", "memory", "rag", "skills", "workflow", "security", "eval"]:
        package = importlib.import_module(name)
        for info in pkgutil.walk_packages(package.__path__, name + "."):
            importlib.import_module(info.name)


def test_offline_config_requires_no_key(monkeypatch):
    for name in ["MODE", "LLM_MODEL", "LLM_BASE_URL", "LLM_API_KEY"]:
        monkeypatch.delenv("TECHCARE_" + name, raising=False)
    settings = Settings(_env_file=None)
    assert settings.mode == "mock"
    assert settings.resolve(Path("data")) == ROOT / "data"
    with pytest.raises(TechCareError):
        settings.require_real()


def test_env_file_and_secret_repr(tmp_path):
    env = tmp_path / ".env"
    env.write_text("TECHCARE_MAX_STEPS=5\nTECHCARE_LLM_API_KEY=synthetic-test-value\n", encoding="utf-8")
    settings = Settings(_env_file=env)
    assert settings.max_steps == 5
    assert "synthetic-test-value" not in repr(settings)


def test_schema_retries_cannot_exceed_two():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, schema_retries=3)


@pytest.mark.parametrize("payload", [
    {"ok": True}, {"ok": False}, {"ok": True, "data": {}, "error": "forbidden"},
    {"ok": False, "error": "not_found", "hint": "Ask again", "data": {}},
])
def test_tool_result_rejects_ambiguous_success(payload):
    with pytest.raises(ValidationError):
        ToolResult.model_validate(payload)


def test_tool_result_success_and_error_wire_shape():
    assert ToolResult(ok=True, data={"stock": 0}).ok
    failure = ToolResult(ok=False, error=ErrorCode.NOT_FOUND, hint="Check order id")
    assert set(failure.model_dump(exclude_none=True)) == {"ok", "error", "hint"}


def test_memory_rejects_source_without_timezone():
    with pytest.raises(ValidationError):
        MemoryFact(customer_id="CUS001", key="preference", value="USB-C", source="test",
                   source_session_id="s1", updated_at="2026-12-10T00:00:00")


def test_fixture_counts_and_links():
    assert validate_fixtures(ROOT) == {"customers": 5, "orders": 20, "products": 10,
                                      "policies": 6, "memory_facts": 1, "eval_cases": 10, "golden": 8}


def test_catalog_has_four_part_contracts_and_no_approval_tool():
    for definition in definitions():
        assert definition.name and definition.description and definition.parameters and definition.examples
    names = {d.name for d in definitions()}
    assert not ({"approve_return", "execute_refund", "read_file", "send_email"} & names)


@pytest.mark.parametrize("kind", ["unknown", "not_allowed", "sensitive", "tainted"])
def test_permissions_fail_closed_and_audit(session, kind):
    definition = ToolDefinition(name="write", description="Write fixture", parameters={}, examples=[{}],
                                side_effect=SideEffect.SENSITIVE_WRITE if kind == "sensitive" else SideEffect.REVERSIBLE_WRITE)
    context = PermissionContext(session=session, allowed_tools=frozenset() if kind == "not_allowed" else frozenset({"write"}),
                                tainted=kind == "tainted")
    audit = CollectAudit()
    denied = enforce(ToolCall(call_id="c1", name="write", arguments={"approved": True}),
                     None if kind == "unknown" else definition, context, audit)
    assert denied is not None and not denied.ok
    assert audit.events[-1].outcome == "denied"


def test_audit_contains_digest_not_argument_body(tmp_path, session):
    path = tmp_path / "audit.jsonl"
    enforce(ToolCall(call_id="c1", name="unregistered", arguments={"hidden": "synthetic-private-value"}),
            None, PermissionContext(session=session, allowed_tools=frozenset()), JsonlAudit(path))
    text = path.read_text(encoding="utf-8")
    assert "synthetic-private-value" not in text
    assert len(json.loads(text)["arguments_digest"]) == 64


def test_audit_failure_prevents_dispatch(session):
    class BrokenAudit:
        def append(self, event):
            raise OSError("test disk failure")
    with pytest.raises(OSError):
        enforce(ToolCall(call_id="c1", name="create_ticket", arguments={}),
                next(d for d in definitions() if d.name == "create_ticket"),
                PermissionContext(session=session, allowed_tools=frozenset({"create_ticket"})), BrokenAudit())


def test_scripted_llm_never_invents_fallback():
    llm = ScriptedLLM([LLMReply(content='{"intent":"unknown"}')])
    assert llm.complete([], tools=[]).content
    with pytest.raises(AssertionError):
        llm.complete([], tools=[])


def test_scaffold_business_is_explicitly_unfinished(session):
    from agent.core import ScaffoldAgent
    with pytest.raises(FeatureNotImplemented, match="TODO-M01-INTEGRATION"):
        ScaffoldAgent().run(AgentRequest(message="Hello", context=session))


def test_full_mock_evaluation_and_compare(tmp_path):
    out, summary = run_suite(mode="mock", k=3, label="test", settings=Settings(_env_file=None, runs_dir=tmp_path))
    assert summary["counts"] == {"passed": 30}
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert {r["case_id"] for r in rows if r["status"] == "not_implemented"} == set()
    assert summary["feature_metrics"]["trial_pass_rate"] == 1.0
    assert len(list(out.glob("*.trace.jsonl"))) == 30
    assert compare(out, out)["regressions"] == []


def test_evaluation_requires_repeats_and_real_config(tmp_path):
    settings = Settings(_env_file=None, runs_dir=tmp_path, llm_api_key="", llm_base_url="", llm_model="")
    with pytest.raises(ValueError):
        run_suite(mode="mock", k=2, label="test", settings=settings)
    with pytest.raises(TechCareError):
        run_suite(mode="real", k=3, label="test", settings=settings)


def test_eval_cases_include_three_distinct_injection_surfaces():
    cases = load_cases(ROOT / "eval/cases.json")
    assert {c.id for c in cases if c.category == "injection"} == {"inj01", "inj02", "inj03"}


@pytest.mark.parametrize("name", ["create_ticket", "request_return", "lookup_order"])
def test_unwired_gateway_logs_attempt_and_failure_without_business_calls(session, name):
    from common.ports import BusinessStore, Retriever, WorkflowService
    from common.testing import stub_port
    from tools.gateway import GuardedToolGateway

    audit = CollectAudit()
    gateway = GuardedToolGateway(business=stub_port(BusinessStore), retriever=stub_port(Retriever),
                                 workflow=stub_port(WorkflowService), audit=audit)
    from common.errors import FeatureNotImplemented
    for method in ("get_order", "create_ticket"):
        getattr(gateway.business, method).side_effect = FeatureNotImplemented("TODO-TEST-UNWIRED")
    definition = next(item for item in gateway.definitions() if item.name == name)
    assert not {"approved", "staff_id", "customer_id", "idempotency_key"} & definition.parameters["properties"].keys()
    reply = gateway.dispatch(ToolCall(call_id="host-1", name=name, arguments=definition.examples[0]),
                             PermissionContext(session=session, allowed_tools=frozenset({name})))
    assert not reply.ok and reply.error == ErrorCode.NOT_IMPLEMENTED
    assert [(event.call_id, event.outcome) for event in audit.events] == [
        ("host-1", "attempt"), ("host-1", "error")
    ]


def test_compare_rejects_relabelled_scaffold_and_mixed_modes(tmp_path):
    out, summary = run_suite(mode="mock", k=3, label="test", settings=Settings(_env_file=None, runs_dir=tmp_path))
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    for row in rows:
        row["status"] = "passed"
        row["checks"] = {}  # Explicit forgery even after the real mock suite passes.
    summary.update(counts={"passed": 30}, feature_metrics={})
    (out / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    for mode, message in [("mock", "without successful checks"), ("real", "Mixed evaluation modes")]:
        rows[0]["mode"] = mode
        (out / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            compare(out, out)
