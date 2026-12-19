"""Configurable provider boundary; importing this module never calls a provider."""
from __future__ import annotations

import json
from typing import Any

from common.config import Settings
from common.contracts import ErrorCode, JsonObject, LLMReply, ToolCall, ToolDefinition
from common.errors import TechCareError


def _tool_to_openai_spec(tool: ToolDefinition) -> JsonObject:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }


def _extract_content(raw_content: Any) -> str | None:
    if raw_content is None:
        return None
    if isinstance(raw_content, str):
        return raw_content
    if isinstance(raw_content, list):
        parts: list[str] = []
        for item in raw_content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
            elif hasattr(item, "text") and isinstance(item.text, str):
                parts.append(item.text)
        return "".join(parts) if parts else None
    return str(raw_content)


def _parse_tool_arguments(raw_arguments: Any) -> JsonObject:
    if isinstance(raw_arguments, dict):
        return dict(raw_arguments)
    if not isinstance(raw_arguments, str):
        raise TechCareError(ErrorCode.INVALID_OUTPUT, "Provider returned non-JSON tool arguments")
    text = raw_arguments.strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        raise TechCareError(ErrorCode.INVALID_OUTPUT, "Provider returned malformed JSON tool arguments") from None
    if not isinstance(parsed, dict):
        raise TechCareError(ErrorCode.INVALID_OUTPUT, "Provider tool arguments must be a JSON object")
    return parsed


class OpenAICompatibleClient:
    """Lazy OpenAI-compatible chat completions client with sanitized errors."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._client: Any | None = None
        self.provider_calls = 0
        self.last_failure = False

    def _get_client(self) -> Any:
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(
                base_url=self.settings.llm_base_url,
                api_key=self.settings.llm_api_key.get_secret_value(),
                timeout=self.settings.timeout_seconds,
                max_retries=0,
            )
        return self._client

    def complete(
        self,
        messages: list[JsonObject],
        *,
        tools: list[ToolDefinition],
        output_schema: JsonObject | None = None,
    ) -> LLMReply:
        self.settings.require_real()
        try:
            client = self._get_client()
        except Exception:
            self.last_failure = True
            raise TechCareError(ErrorCode.INTERNAL, "Unable to initialize LLM client") from None

        kwargs: JsonObject = {
            "model": self.settings.llm_model,
            "messages": messages,
        }
        if tools:
            kwargs["tools"] = [_tool_to_openai_spec(t) for t in tools]
        if output_schema is not None:
            if self.settings.llm_output_format == "json_schema":
                schema_name = str(output_schema.get("title", "structured_output"))
                kwargs["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "schema": output_schema,
                    },
                }
            else:
                kwargs["response_format"] = {"type": "json_object"}

        try:
            from openai import APITimeoutError, OpenAIError
        except Exception:  # pragma: no cover - defensive import guard
            APITimeoutError = TimeoutError  # type: ignore[assignment]
            OpenAIError = Exception  # type: ignore[assignment]

        try:
            self.provider_calls += 1
            response = client.chat.completions.create(**kwargs)
        except (APITimeoutError, TimeoutError):
            self.last_failure = True
            raise TechCareError(ErrorCode.TIMEOUT, "LLM provider request timed out") from None
        except OpenAIError:
            self.last_failure = True
            raise TechCareError(ErrorCode.INTERNAL, "LLM provider request failed") from None
        except TechCareError:
            raise
        except Exception:
            self.last_failure = True
            raise TechCareError(ErrorCode.INTERNAL, "Unexpected LLM client failure") from None

        choices = getattr(response, "choices", None)
        if not choices:
            raise TechCareError(ErrorCode.INVALID_OUTPUT, "LLM provider returned no completion choices")

        message = choices[0].message
        content = _extract_content(getattr(message, "content", None))
        raw_calls = getattr(message, "tool_calls", None) or []
        parsed_calls: list[ToolCall] = []
        for idx, tc in enumerate(raw_calls):
            fn = getattr(tc, "function", None)
            name = getattr(fn, "name", None) if fn is not None else None
            raw_args = getattr(fn, "arguments", None) if fn is not None else None
            call_id = getattr(tc, "id", None) or f"provider-call-{idx}"
            if not isinstance(name, str) or not name:
                raise TechCareError(ErrorCode.INVALID_OUTPUT, "Provider returned a tool call without a name")
            parsed_calls.append(
                ToolCall(
                    call_id=str(call_id),
                    name=name,
                    arguments=_parse_tool_arguments(raw_args),
                )
            )

        return LLMReply(content=content, tool_calls=parsed_calls)
