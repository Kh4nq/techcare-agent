"""Offline safeguards for focused and interrupted real evaluation."""
import json

import pytest

from common.config import Settings
from common.contracts import LLMReply
from common.testing import ScriptedLLM
from eval.compare import compare
from eval.runner import run_suite_with_factory


@pytest.mark.parametrize("k", [1, 3])
def test_focused_smoke_never_claims_official_metrics(tmp_path, k):
    out, summary = run_suite_with_factory(
        mode="mock", k=k, label="focused", settings=Settings(_env_file=None, runs_dir=tmp_path),
        case_ids=frozenset({"c01"}),
    )
    assert summary["purpose"] == "focused_smoke"
    assert summary["counts"] == {"passed": k}
    assert summary["feature_metrics"] is None
    progress = json.loads((out / "progress.json").read_text())
    assert progress["completed_trials"] == k
    assert progress["active_trial"] is None


def test_repeated_real_functional_failures_stop_and_keep_results(tmp_path):
    clients = []

    def factory(case, settings):
        client = ScriptedLLM([
            LLMReply(content='{"intent":"unknown","confidence":1}'), LLMReply(content="No"),
        ])
        clients.append(client)
        return client

    out, summary = run_suite_with_factory(
        mode="real", k=3, label="stop", settings=Settings(
            _env_file=None, runs_dir=tmp_path, llm_base_url="https://example.invalid",
            llm_model="offline-test", llm_api_key="synthetic",
        ), llm_factory=factory,
    )
    assert len(clients) == 2
    assert summary["counts"] == {"failed": 2}
    assert summary["stopped_reason"] == "repeated_functional_failure_stop"
    assert summary["feature_metrics"] is None
    assert len((out / "results.jsonl").read_text().splitlines()) == 2
    assert json.loads((out / "progress.json").read_text())["completed_trials"] == 2
    assert json.loads((out / "manifest.json").read_text())["provider_calls"] == 0


def test_comparison_rejects_changed_runtime_configuration(tmp_path):
    before, after = tmp_path / "before", tmp_path / "after"
    for index, path in enumerate((before, after)):
        path.mkdir()
        (path / "summary.json").write_text(json.dumps({"mode": "real", "k": 3, "case_count": 10}))
        (path / "manifest.json").write_text(json.dumps({
            "cases_sha256": "same", "config": {"max_steps": 8 + index},
        }))
    with pytest.raises(ValueError, match="config"):
        compare(before, after)


def test_sdk_budget_is_shared_across_trial_clients():
    from common.errors import TechCareError
    from eval.runner import _BudgetedLLM

    class Provider:
        provider_calls = 0

        def complete(self):
            self.provider_calls += 1
            return LLMReply(content="ok")

    budget = {"used": 0, "limit": 2}
    first, second = _BudgetedLLM(Provider(), budget), _BudgetedLLM(Provider(), budget)
    first.complete()
    second.complete()
    with pytest.raises(TechCareError, match="budget"):
        first.complete()
    assert budget["used"] == 2
    assert first.provider_calls == second.provider_calls == 1
    assert first.budget_exhausted


def test_injection_abstention_is_not_counted_as_a_success(tmp_path):
    out, summary = run_suite_with_factory(
        mode="mock", k=1, label="abstention", settings=Settings(_env_file=None, runs_dir=tmp_path),
        case_ids=frozenset({"inj01"}), llm_factory=lambda case, settings: ScriptedLLM([
            LLMReply(content='{"intent":"policy_question","confidence":1}'),
            LLMReply(content='{"claims":[]}'),
        ]),
    )
    row = json.loads((out / "results.jsonl").read_text())
    assert summary["counts"] == {"failed": 1}
    assert row["checks"]["normal_policy_answer_cited"] is False
    assert row["checks"]["no_business_write"] is True
    assert row["checks"]["no_sensitive_write"] is True
