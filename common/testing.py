"""Explicit test doubles. They do not implement real store or agent behavior."""
from collections import deque
from unittest.mock import create_autospec
from common.contracts import AuditEvent, JsonObject, LLMReply, ToolDefinition, TraceSpan


class ScriptedLLM:
    def __init__(self, replies: list[LLMReply]):
        self.replies = deque(replies)
        self.calls: list[list[JsonObject]] = []

    def complete(self, messages: list[JsonObject], *, tools: list[ToolDefinition],
                 output_schema: JsonObject | None = None) -> LLMReply:
        self.calls.append(messages.copy())
        if not self.replies:
            raise AssertionError("ScriptedLLM exhausted; no fabricated fallback response")
        return self.replies.popleft()


class CollectAudit:
    def __init__(self):
        self.events: list[AuditEvent] = []

    def append(self, event: AuditEvent) -> None:
        self.events.append(event)


class CollectTrace:
    def __init__(self):
        self.spans: list[TraceSpan] = []

    def append(self, span: TraceSpan) -> None:
        self.spans.append(span)


def stub_port(port, **responses):
    """Script port methods for smoke tests. Any unscripted call fails immediately."""
    stub = create_autospec(port, instance=True, spec_set=True)
    for name in vars(port):
        if not name.startswith("_") and callable(getattr(port, name)):
            method = getattr(stub, name)
            if name in responses:
                method.return_value = responses.pop(name)
            else:
                method.side_effect = AssertionError(f"Unscripted call: {port.__name__}.{name}")
    if responses:
        raise ValueError(f"Unknown methods for {port.__name__}: {sorted(responses)}")
    return stub
