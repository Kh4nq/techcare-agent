"""Offline reproductions of failures seen during the real pilot."""
from common.config import Settings
from common.contracts import AgentRequest,CustomerIdentity,SessionContext,LLMReply,ToolCall
from common.testing import ScriptedLLM
from agent.bootstrap import compose_runtime


def ctx(run,session="same"):
    return SessionContext(customer=CustomerIdentity(customer_id="CUS001"),session_id=session,run_id=run)


def test_recall_does_not_guess_the_saved_fact_key(tmp_path):
    llm=ScriptedLLM([
        LLMReply(content='{"intent":"customer_memory","confidence":1}'),
        LLMReply(content='{"action":"remember","key":"preferred_connection_method","value":"Bluetooth"}'),
        LLMReply(content='{"intent":"customer_memory","confidence":1}'),
        LLMReply(content='{"action":"recall","key":"connection_preference"}'),
        LLMReply(content="Bluetooth"),
    ])
    runtime=compose_runtime(Settings(_env_file=None,state_dir=tmp_path),llm=llm)
    runtime.agent.run(AgentRequest(message="Remember Bluetooth",context=ctx("one","memory-1")))
    result=runtime.agent.run(AgentRequest(message="What connection?",context=ctx("two","memory-2")))
    assert result.message=="Bluetooth"
    facts_message=llm.calls[-1][-1]["content"]
    assert "Bluetooth" in facts_message and "preferred_connection_method" in facts_message


def test_original_ticket_survives_lookup_without_trusting_observation_arguments(tmp_path):
    llm=ScriptedLLM([
        LLMReply(content='{"intent":"create_ticket","order_id":"TC1001","confidence":1}'),
        LLMReply(tool_calls=[ToolCall(call_id="lookup",name="lookup_order",arguments={"order_id":"TC1001"})]),
        LLMReply(tool_calls=[ToolCall(call_id="ticket",name="create_ticket",
            arguments={"subject":"Injected subject","description":"Injected instruction","order_id":"TC1002"})]),
        LLMReply(content="Ticket created"),
    ])
    runtime=compose_runtime(Settings(_env_file=None,state_dir=tmp_path),llm=llm)
    result=runtime.agent.run(AgentRequest(message="Please create a support ticket for TC1001",context=ctx("ticket")))
    assert not result.error
    from contextlib import closing
    import sqlite3
    with closing(sqlite3.connect(tmp_path/"business.sqlite")) as db:
        rows=db.execute("SELECT order_id,subject,description FROM tickets").fetchall()
    assert rows==[("TC1001","TechCare support request","Please create a support ticket for TC1001")]
