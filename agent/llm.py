"""Configurable provider boundary; importing this module never calls a provider."""
from common.config import Settings
from common.contracts import JsonObject, LLMReply, ToolDefinition
from common.errors import FeatureNotImplemented


class OpenAICompatibleClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def complete(self, messages: list[JsonObject], *, tools: list[ToolDefinition],
                 output_schema: JsonObject | None = None) -> LLMReply:
        self.settings.require_real()
        # TODO: lazy client, max_retries=0, bounded schema retry in core only.
        # Do not send credentials to trace, add temperature, or guess an endpoint.
        raise FeatureNotImplemented("TODO-M01-LLM")
