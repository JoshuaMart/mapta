"""LLM adapter for any **Chat Completions** endpoint.

Three providers are known (see :data:`mapta.config.PROVIDERS`):

* ``openrouter``: OpenRouter, every model in its catalogue;
* ``deepseek``: DeepSeek's official API (api.deepseek.com);
* ``openai-compatible``: any other server speaking the same format.

They share the wire format and differ only in how reasoning, cost accounting
and routing are requested, which :func:`_provider_params` keeps in one place.
The ``openai`` package is used only as a typed HTTP client.

The wire format and the transcript shape are this module's business alone,
which is what keeps the agent loop free of provider details.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

# httpx2 is httpx 2.x under its new name; it is what the openai SDK expects.
import httpx2 as httpx
from openai import AsyncOpenAI

from ...config import LLMSettings
from ...domain import JSONObject, LLMError, ModelResponse, ToolCall, ToolSpec, TranscriptItem

__all__ = ["ChatCompletionsClient"]

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ChatCompletionsClient:
    """Adapter implementing :class:`~mapta.domain.ports.LLMClient`."""

    settings: LLMSettings
    #: Optional transport seam, for proxies, custom timeouts and tests.
    http_client: httpx.AsyncClient | None = None
    _client: AsyncOpenAI | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        logger.info(
            "LLM: %s | model: %s | base_url: %s",
            self.settings.label,
            self.settings.model,
            self.settings.base_url,
        )

    @property
    def client(self) -> AsyncOpenAI:
        """The SDK client, created on first use so imports need no API key."""
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.settings.api_key,
                base_url=self.settings.base_url,
                default_headers=self.settings.default_headers,
                http_client=self.http_client,
            )
        return self._client

    async def aclose(self) -> None:
        """Release the SDK's connection pool."""
        if self._client is not None:
            await self._client.close()
            self._client = None

    # --- transcript items -------------------------------------------------

    def developer_message(self, text: str) -> TranscriptItem:
        # `system` is accepted everywhere; `developer` is an OpenAI-only role
        # that DeepSeek and most models behind OpenRouter reject.
        return {"role": "system", "content": text}

    def user_message(self, text: str) -> TranscriptItem:
        return {"role": "user", "content": text}

    def tool_output(self, call_id: str, output: str) -> TranscriptItem:
        return {"role": "tool", "tool_call_id": call_id, "content": output}

    # --- the call ---------------------------------------------------------

    async def respond(
        self,
        *,
        transcript: Sequence[TranscriptItem],
        tools: Sequence[ToolSpec],
        metadata: JSONObject | None = None,
    ) -> ModelResponse:
        if metadata:
            # Chat Completions has no portable metadata field; keep it for tracing.
            logger.debug("request metadata: %s", metadata)

        request: dict[str, Any] = {
            "model": self.settings.model,
            "messages": list(transcript),
        }
        # An empty list is refused by OpenAI ("[] is too short"): a turn meant
        # to have no tools, such as a closing report, simply omits the field.
        if tools:
            request["tools"] = [self._tool_definition(spec) for spec in tools]
        if self.settings.max_tokens is not None:
            request["max_tokens"] = self.settings.max_tokens
        # Provider extensions the SDK does not model as named arguments travel in
        # extra_body, which the SDK merges into the top level of the JSON body.
        if extra_body := _provider_params(self.settings):
            request["extra_body"] = extra_body

        try:
            completion = await self.client.chat.completions.create(**request)
        except Exception as exc:
            raise LLMError(f"{self.settings.label} request failed: {exc}") from exc

        return _normalise(
            completion, self.settings.label, echo_reasoning=_must_echo_reasoning(self.settings)
        )

    def _tool_definition(self, spec: ToolSpec) -> JSONObject:
        """Chat Completions nests the tool under a ``function`` key."""
        function: JSONObject = {
            "name": spec.name,
            "description": spec.description,
            "parameters": spec.parameters,
        }
        # Not every provider honours strict mode (DeepSeek only on /beta);
        # sending it only when it is both derivable and wanted keeps them usable.
        if spec.strict and self.settings.strict_tools:
            function["strict"] = True
        return {"type": "function", "function": function}


def _provider_params(settings: LLMSettings) -> dict[str, Any]:
    """The request fields that differ from one provider to the next."""
    params: dict[str, Any] = {}
    match settings.provider:
        case "openrouter":
            if settings.sends_reasoning:
                # OpenRouter's unified reasoning parameter; ignored by models
                # that do not reason, so it is safe across the catalogue.
                params["reasoning"] = {"effort": settings.reasoning_effort}
            if settings.track_cost:
                # Returns token counts *and* the generation's cost in `usage`.
                params["usage"] = {"include": True}
            if order := settings.provider_order:
                params["provider"] = {
                    "order": list(order),
                    "allow_fallbacks": settings.allow_fallbacks,
                }
        case "deepseek":
            # Thinking is on by default at DeepSeek; turn it off explicitly for
            # "none". The effort maps low->low, medium/high->high, max->max.
            if settings.sends_reasoning:
                params["thinking"] = {"type": "enabled"}
                params["reasoning_effort"] = settings.reasoning_effort
            else:
                params["thinking"] = {"type": "disabled"}
        case _:
            # Standard Chat Completions field; omitted for "none".
            if settings.sends_reasoning:
                params["reasoning_effort"] = settings.reasoning_effort
    return params


def _must_echo_reasoning(settings: LLMSettings) -> bool:
    """Whether a tool-call turn must travel back with ``reasoning_content``.

    DeepSeek's thinking mode answers 400 when it is missing, whether DeepSeek is
    called directly or its model is reached through a gateway.
    """
    model = settings.model.rsplit("/", 1)[-1].casefold()
    return settings.provider == "deepseek" or model.startswith("deepseek")


def _normalise(
    completion: Any, label: str = "The provider", *, echo_reasoning: bool = False
) -> ModelResponse:
    """Convert a Chat Completions answer into the domain's :class:`ModelResponse`."""
    choices = getattr(completion, "choices", None) or []
    if not choices:
        # OpenRouter reports some upstream failures with HTTP 200 and no choice.
        detail = getattr(completion, "error", None) or completion
        raise LLMError(f"{label} returned no choices: {detail}")

    choice = choices[0]
    finish_reason = getattr(choice, "finish_reason", None)
    if finish_reason == "length":
        logger.warning(
            "The model hit its output limit mid-answer; tool-call arguments may be "
            "truncated. Raise MAX_TOKENS, or pick a model with a larger output budget."
        )

    message = choice.message

    tool_calls = tuple(
        ToolCall(
            call_id=call.id,
            name=call.function.name,
            raw_arguments=call.function.arguments,
        )
        for call in (getattr(message, "tool_calls", None) or [])
    )

    # The assistant turn is echoed back verbatim on the next round; dumping it
    # keeps vendor extras that some models need: OpenRouter's reasoning_details,
    # and DeepSeek's reasoning_content, which it answers 400 without once tools
    # are in play.
    item = message.model_dump(exclude_none=True)
    item.setdefault("role", "assistant")

    named = "reasoning_content" in (getattr(message, "model_extra", None) or {})
    if item.get("tool_calls") and "reasoning_content" not in item and (echo_reasoning or named):
        # A turn on which the model did not think comes back with
        # `reasoning_content: null`, which `exclude_none` drops, and DeepSeek
        # refuses a tool-call turn echoed without the field. Empty is what the
        # model produced; absent is what gets refused. Other models get nothing
        # invented unless the provider itself named the field.
        item["reasoning_content"] = ""

    return ModelResponse(
        text=getattr(message, "content", None) or "",
        tool_calls=tool_calls,
        items=(item,),
        usage=getattr(completion, "usage", None),
        response_id=getattr(completion, "id", None),
        finish_reason=finish_reason,
    )
