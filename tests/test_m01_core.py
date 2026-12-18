"""M01 smoke. Replace the scripted response with a call to classify during implementation."""
from common.contracts import Intent, IntentOutput, LLMReply
from common.testing import ScriptedLLM


def test_scripted_intent_contract():
    llm = ScriptedLLM([LLMReply(content='{"intent":"order_lookup","order_id":"TC1001","confidence":1}')])
    reply = llm.complete([], tools=[], output_schema=IntentOutput.model_json_schema())
    assert IntentOutput.model_validate_json(reply.content).intent == Intent.ORDER
