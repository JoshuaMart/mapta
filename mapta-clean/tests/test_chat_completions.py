"""The Chat Completions adapter owns the wire format; this pins it down per provider."""

import json

import httpx2 as httpx
import pytest

from mapta.config import LLMSettings
from mapta.domain import LLMError, ToolSpec
from mapta.infrastructure.llm import ChatCompletionsClient

SPEC = ToolSpec(
    name="sandbox_run_command",
    description="Run a command.",
    parameters={"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    strict=True,
)


def completion(**message) -> dict:
    return {
        "id": "gen-1",
        "choices": [
            {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", **message}}
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12, "cost": 0.0004},
    }


def client_for(body, captured: list[httpx.Request], **settings_overrides) -> ChatCompletionsClient:
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=body() if callable(body) else body)

    settings = LLMSettings(api_key="sk-or", **settings_overrides)
    return ChatCompletionsClient(
        settings, httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )


@pytest.fixture
def captured() -> list[httpx.Request]:
    return []


async def test_requests_go_to_openrouter_chat_completions(captured):
    client = client_for(completion(content="hi"), captured)
    await client.respond(transcript=[], tools=[])
    assert str(captured[0].url) == "https://openrouter.ai/api/v1/chat/completions"


async def test_attribution_headers_are_sent(captured):
    client = client_for(completion(content="hi"), captured, app_name="recon", site_url="https://x.test")
    await client.respond(transcript=[], tools=[])
    assert captured[0].headers["x-title"] == "recon"
    assert captured[0].headers["http-referer"] == "https://x.test"


async def test_tools_are_nested_under_a_function_key(captured):
    client = client_for(completion(content="hi"), captured)
    await client.respond(transcript=[], tools=[SPEC])
    tools = json.loads(captured[0].content)["tools"]
    assert tools == [
        {
            "type": "function",
            "function": {
                "name": "sandbox_run_command",
                "description": "Run a command.",
                "parameters": SPEC.parameters,
                "strict": True,
            },
        }
    ]


async def test_strict_can_be_turned_off_for_vendors_that_reject_it(captured):
    client = client_for(completion(content="hi"), captured, strict_tools=False)
    await client.respond(transcript=[], tools=[SPEC])
    assert "strict" not in json.loads(captured[0].content)["tools"][0]["function"]


async def test_reasoning_and_cost_accounting_are_requested(captured):
    client = client_for(completion(content="hi"), captured, reasoning_effort="low")
    await client.respond(transcript=[], tools=[])
    body = json.loads(captured[0].content)
    assert body["reasoning"] == {"effort": "low"}
    assert body["usage"] == {"include": True}


async def test_reasoning_is_omitted_when_disabled(captured):
    client = client_for(completion(content="hi"), captured, reasoning_effort="none")
    await client.respond(transcript=[], tools=[])
    assert "reasoning" not in json.loads(captured[0].content)


async def test_provider_routing_is_forwarded(captured):
    client = client_for(
        completion(content="hi"), captured, provider_order=("anthropic",), allow_fallbacks=False
    )
    await client.respond(transcript=[], tools=[])
    body = json.loads(captured[0].content)
    assert body["provider"] == {"order": ["anthropic"], "allow_fallbacks": False}


def test_transcript_items_use_roles_every_vendor_accepts():
    client = ChatCompletionsClient(LLMSettings(api_key="sk-or"))
    # `developer` is OpenAI-only; OpenRouter normalises `system` for all vendors.
    assert client.developer_message("be brief") == {"role": "system", "content": "be brief"}
    assert client.user_message("go") == {"role": "user", "content": "go"}
    assert client.tool_output("call_1", "done") == {
        "role": "tool",
        "tool_call_id": "call_1",
        "content": "done",
    }


async def test_tool_calls_are_normalised(captured):
    body = completion(
        content=None,
        tool_calls=[
            {
                "id": "call_1",
                "type": "function",
                "function": {"name": "sandbox_run_command", "arguments": '{"command": "ls"}'},
            }
        ],
    )
    response = await client_for(body, captured).respond(transcript=[], tools=[SPEC])

    assert len(response.tool_calls) == 1
    call = response.tool_calls[0]
    assert (call.call_id, call.name) == ("call_1", "sandbox_run_command")
    assert call.raw_arguments == '{"command": "ls"}'
    assert response.text == ""


async def test_the_assistant_turn_is_echoed_back_for_the_next_round(captured):
    body = completion(
        content=None,
        tool_calls=[
            {
                "id": "call_1",
                "type": "function",
                "function": {"name": "sandbox_run_command", "arguments": "{}"},
            }
        ],
    )
    response = await client_for(body, captured).respond(transcript=[], tools=[SPEC])
    (item,) = response.items
    assert item["role"] == "assistant"
    assert item["tool_calls"][0]["id"] == "call_1"


async def test_usage_including_cost_is_carried_through(captured):
    response = await client_for(completion(content="hi"), captured).respond(transcript=[], tools=[])
    from mapta.application.usage import normalise_usage

    usage = normalise_usage(response.usage)
    assert usage["total_tokens"] == 12
    assert usage["cost"] == 0.0004


async def test_plain_text_answer(captured):
    response = await client_for(completion(content="all clear"), captured).respond(
        transcript=[], tools=[]
    )
    assert response.text == "all clear"
    assert response.tool_calls == ()
    assert response.response_id == "gen-1"


async def test_an_empty_choices_list_is_an_llm_error(captured):
    client = client_for({"id": "gen-1", "choices": []}, captured)
    with pytest.raises(LLMError, match="no choices"):
        await client.respond(transcript=[], tools=[])


async def test_transport_failures_become_llm_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unreachable")

    client = ChatCompletionsClient(
        LLMSettings(api_key="sk-or"),
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(LLMError, match="OpenRouter request failed"):
        await client.respond(transcript=[], tools=[])


async def test_max_tokens_is_sent_when_configured(captured):
    client = client_for(completion(content="hi"), captured, max_tokens=8000)
    await client.respond(transcript=[], tools=[])
    assert json.loads(captured[0].content)["max_tokens"] == 8000


async def test_max_tokens_is_omitted_by_default(captured):
    client = client_for(completion(content="hi"), captured)
    await client.respond(transcript=[], tools=[])
    assert "max_tokens" not in json.loads(captured[0].content)


async def test_a_cut_off_answer_is_reported(captured):
    body = completion(content="partial")
    body["choices"][0]["finish_reason"] = "length"
    response = await client_for(body, captured).respond(transcript=[], tools=[])
    assert response.finish_reason == "length"
    assert response.truncated is True


async def test_a_complete_answer_is_not_flagged(captured):
    response = await client_for(completion(content="done"), captured).respond(
        transcript=[], tools=[]
    )
    assert response.truncated is False


# --- DeepSeek -------------------------------------------------------------


def deepseek(body, captured, **overrides) -> ChatCompletionsClient:
    return client_for(body, captured, provider="deepseek", **overrides)


async def test_deepseek_requests_go_to_the_official_api(captured):
    await deepseek(completion(content="hi"), captured).respond(transcript=[], tools=[])
    request = captured[0]
    assert str(request.url) == "https://api.deepseek.com/chat/completions"
    assert json.loads(request.content)["model"] == "deepseek-flash"
    # OpenRouter's attribution headers are not sent elsewhere.
    assert "x-title" not in request.headers


async def test_deepseek_thinking_and_effort_are_requested(captured):
    await deepseek(completion(content="hi"), captured, reasoning_effort="max").respond(
        transcript=[], tools=[]
    )
    body = json.loads(captured[0].content)
    assert body["thinking"] == {"type": "enabled"}
    assert body["reasoning_effort"] == "max"
    # No OpenRouter extensions.
    assert not {"reasoning", "usage", "provider"} & body.keys()


async def test_deepseek_thinking_is_disabled_for_none(captured):
    await deepseek(completion(content="hi"), captured, reasoning_effort="none").respond(
        transcript=[], tools=[]
    )
    body = json.loads(captured[0].content)
    assert body["thinking"] == {"type": "disabled"}
    assert "reasoning_effort" not in body


async def test_deepseek_strict_is_off_outside_the_beta_endpoint(captured):
    await deepseek(completion(content="hi"), captured).respond(transcript=[], tools=[SPEC])
    assert "strict" not in json.loads(captured[0].content)["tools"][0]["function"]


async def test_deepseek_strict_is_on_with_the_beta_endpoint(captured):
    client = deepseek(completion(content="hi"), captured, base_url="https://api.deepseek.com/beta")
    await client.respond(transcript=[], tools=[SPEC])
    assert str(captured[0].url) == "https://api.deepseek.com/beta/chat/completions"
    assert json.loads(captured[0].content)["tools"][0]["function"]["strict"] is True


async def test_deepseek_reasoning_content_is_echoed_back(captured):
    # DeepSeek answers 400 when reasoning_content is dropped while tools are in play.
    body = completion(
        content="",
        reasoning_content="Need to list files first.",
        tool_calls=[
            {
                "id": "call_1",
                "type": "function",
                "function": {"name": "sandbox_run_command", "arguments": "{}"},
            }
        ],
    )
    response = await deepseek(body, captured).respond(transcript=[], tools=[SPEC])
    (item,) = response.items
    assert item["reasoning_content"] == "Need to list files first."


async def test_deepseek_errors_name_the_provider():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unreachable")

    client = ChatCompletionsClient(
        LLMSettings(api_key="sk-ds", provider="deepseek"),
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(LLMError, match="DeepSeek request failed"):
        await client.respond(transcript=[], tools=[])


# --- any other compatible server ------------------------------------------


async def test_openai_compatible_sends_the_standard_effort_field_only(captured):
    client = client_for(
        completion(content="hi"),
        captured,
        provider="openai-compatible",
        base_url="http://localhost:8000/v1",
        model="qwen3",
        reasoning_effort="low",
    )
    await client.respond(transcript=[], tools=[SPEC])
    body = json.loads(captured[0].content)
    assert str(captured[0].url) == "http://localhost:8000/v1/chat/completions"
    assert body["reasoning_effort"] == "low"
    assert not {"reasoning", "usage", "provider", "thinking"} & body.keys()
    assert "strict" not in body["tools"][0]["function"]


# --- reasoning echoed on every tool-call turn ------------------------------


def _tool_turn(**message_extra) -> dict:
    call = {
        "id": "call-1",
        "type": "function",
        "function": {"name": "sandbox_run_command", "arguments": "{}"},
    }
    message = {"role": "assistant", "content": None, "tool_calls": [call]} | message_extra
    choice = {"index": 0, "finish_reason": "tool_calls", "message": message}
    return {"id": "gen-3", "choices": [choice]}


async def test_a_null_reasoning_is_echoed_back_empty(captured):
    """A turn the model did not think on comes back with `reasoning_content: null`,
    which `exclude_none` dropped; DeepSeek refuses the echo without it."""
    answer = await deepseek(_tool_turn(reasoning_content=None), captured).respond(
        transcript=[], tools=[SPEC]
    )
    assert answer.items[0]["reasoning_content"] == ""


async def test_a_deepseek_tool_turn_carries_reasoning_even_when_absent(captured):
    answer = await deepseek(_tool_turn(), captured).respond(transcript=[], tools=[SPEC])
    assert answer.items[0]["reasoning_content"] == ""


async def test_a_deepseek_model_behind_openrouter_also_carries_it(captured):
    client = client_for(_tool_turn(), captured, model="deepseek/deepseek-v4-pro")
    answer = await client.respond(transcript=[], tools=[SPEC])
    assert answer.items[0]["reasoning_content"] == ""


async def test_real_reasoning_is_echoed_untouched(captured):
    answer = await deepseek(_tool_turn(reasoning_content="look at q first"), captured).respond(
        transcript=[], tools=[SPEC]
    )
    assert answer.items[0]["reasoning_content"] == "look at q first"


async def test_other_models_get_no_reasoning_field_invented(captured):
    answer = await client_for(_tool_turn(), captured).respond(transcript=[], tools=[SPEC])
    assert "reasoning_content" not in answer.items[0]


async def test_a_plain_answer_gets_no_reasoning_field(captured):
    answer = await deepseek(completion(content="done"), captured).respond(transcript=[], tools=[])
    assert "reasoning_content" not in answer.items[0]
