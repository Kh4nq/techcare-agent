"""Executable approval skeleton; positive side effects intentionally unavailable."""
from typing import Any, TypedDict
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from common.errors import FeatureNotImplemented


class ApprovalGraphState(TypedDict, total=False):
    request: dict[str, Any]
    status: str


def build_graph(checkpointer: BaseCheckpointSaver):
    def await_staff(state: ApprovalGraphState):
        decision = interrupt({"request": state["request"], "question": "Staff approval required"})
        # False can only reject. No dictionary/LLM flag can authorize execution.
        if isinstance(decision, dict) and decision.get("approved") is False:
            return {"status": "rejected"}
        raise FeatureNotImplemented("TODO-M04-VERIFY-HUMAN-AND-EXECUTE")

    graph = StateGraph(ApprovalGraphState)
    graph.add_node("await_staff", await_staff)
    graph.add_edge(START, "await_staff")
    graph.add_edge("await_staff", END)
    return graph.compile(checkpointer=checkpointer)
