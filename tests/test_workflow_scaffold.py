"""Tests prove pause/reject scaffolding only, never approved refund execution."""
import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from common.errors import TechCareError
from common.contracts import ErrorCode
from workflow.graph import build_graph


def test_interrupt_survives_reopen_and_rejection_has_no_effect(tmp_path):
    path = str(tmp_path / "checkpoint.sqlite")
    config = {"configurable": {"thread_id": "scaffold-request"}}
    with SqliteSaver.from_conn_string(path) as saver:
        graph = build_graph(saver)
        result = graph.invoke({"request": {"order_id": "TC1001"}, "status": "pending_approval"}, config)
        assert result["__interrupt__"]
    with SqliteSaver.from_conn_string(path) as saver:
        graph = build_graph(saver)
        assert graph.get_state(config).next == ("await_staff",)
        result = graph.invoke(Command(resume={"approved": False}), config)
        assert result["status"] == "rejected"
        assert "transaction_id" not in result


def test_forged_positive_decision_never_executes(tmp_path):
    config = {"configurable": {"thread_id": "forged"}}
    with SqliteSaver.from_conn_string(str(tmp_path / "checkpoint.sqlite")) as saver:
        graph = build_graph(saver)
        graph.invoke({"request": {"order_id": "TC1001"}}, config)
        with pytest.raises(TechCareError) as error:
            graph.invoke(Command(resume={"approved": True, "staff_id": "llm"}), config)

        assert error.value.code == ErrorCode.FORBIDDEN
        assert graph.get_state(config).values.get("status") != "executed"
