"""Full local pipeline with real ports and scripted model only."""
import json
from common.config import Settings,ROOT
from common.contracts import AgentRequest,CustomerIdentity,SessionContext,LLMReply
from common.testing import ScriptedLLM
from agent.bootstrap import compose_runtime


def test_unsupported_question_abstains_without_fabricated_claims(tmp_path):
    llm=ScriptedLLM([LLMReply(content='{"intent":"policy_question","confidence":1}'),
                     LLMReply(content='{"claims":[]}')])
    runtime=compose_runtime(Settings(_env_file=None,state_dir=tmp_path),llm=llm)
    response=runtime.agent.run(AgentRequest(message="Chính sách thanh toán bằng tiền điện tử là gì?",
        context=SessionContext(customer=CustomerIdentity(customer_id="CUS001"),session_id="s",run_id="r")))
    assert response.status.value == "needs_input"
    assert not response.claims


def test_real_eval_stops_on_provider_failure_without_retrying_cases(tmp_path):
    from eval.runner import run_suite_with_factory
    from common.errors import TechCareError
    from common.contracts import ErrorCode
    class FailedProvider:
        provider_calls=0
        last_failure=False
        def complete(self,*a,**kw):
            self.provider_calls+=1
            self.last_failure=True
            raise TechCareError(ErrorCode.TIMEOUT,"LLM provider request timed out")
    provider=FailedProvider()
    out,summary=run_suite_with_factory(mode="real",k=3,label="provider-failure",
        settings=Settings(_env_file=None,runs_dir=tmp_path,llm_model="fake",llm_base_url="https://example.invalid",llm_api_key="synthetic"),
        llm_factory=lambda case,settings:provider)
    assert provider.provider_calls==1
    assert summary["feature_metrics"] is None
    assert summary["stopped_reason"]=="provider_failure_stop"
    assert len((out/"results.jsonl").read_text().splitlines())==1
    assert json.loads((out/"manifest.json").read_text())["provider_calls"]==1
