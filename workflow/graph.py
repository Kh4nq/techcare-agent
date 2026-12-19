"""Durable pause with host-only completion receipts; nodes never write business data."""
from uuid import uuid4
from typing import Any, TypedDict
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from common.contracts import ErrorCode
from common.errors import TechCareError


_RECEIPTS: dict[str, tuple[dict, str]] = {}


def _finish_checkpoint(graph, config: dict, request: dict, status: str) -> None:
    """Acknowledge a transaction already verified by ReturnWorkflow."""
    token = str(uuid4())
    _RECEIPTS[token] = (request, status)
    try:
        graph.invoke(Command(resume={"host_receipt": token}), config)
    finally:
        _RECEIPTS.pop(token, None)


class ApprovalGraphState(TypedDict, total=False):
    request: dict[str, Any]
    status: str


def build_graph(checkpointer: BaseCheckpointSaver):
    def await_staff(state: ApprovalGraphState):
        decision = interrupt({"request": state["request"], "question": "Staff approval required"})
        token = decision.get("host_receipt") if isinstance(decision, dict) else None
        receipt = _RECEIPTS.get(token) if isinstance(token, str) else None
        if receipt is not None and receipt[0] == state["request"]:
            return {"status": receipt[1]}
        # False can only reject. No dictionary/LLM flag can authorize execution.
        if isinstance(decision, dict) and decision.get("approved") is False:
            return {"status": "rejected"}
        raise TechCareError(ErrorCode.FORBIDDEN, "Only the trusted workflow may complete approval")

    graph = StateGraph(ApprovalGraphState)
    graph.add_node("await_staff", await_staff)
    graph.add_edge(START, "await_staff")
    graph.add_edge("await_staff", END)
    return graph.compile(checkpointer=checkpointer)
