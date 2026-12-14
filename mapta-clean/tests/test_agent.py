"""The agent loop: rounds, tool subsets, budgets and usage accounting."""

from conftest import FakeLLM, call, response
from mapta.application import AgentLoop, AgentProfile
from mapta.application.tools import ToolContext, ToolRegistry, tool
from mapta.domain import LLMError, ModelResponse


@tool
async def ping(ctx: ToolContext) -> str:
    """Return pong."""
    return "pong"


@tool
async def secret(ctx: ToolContext) -> str:
    """A tool the profile hides."""
    return "nope"


def loop_for(llm, profile: AgentProfile) -> AgentLoop:
    return AgentLoop(llm=llm, registry=ToolRegistry.of([ping, secret]), profile=profile)


PROFILE = AgentProfile(name="tester", system_prompt="be brief", max_rounds=10)


async def test_returns_text_when_no_tools_are_requested(ctx):
    llm = FakeLLM([ModelResponse(text="all clear", tool_calls=(), items=())])
    assert await loop_for(llm, PROFILE).run("go", ctx) == "all clear"


async def test_runs_tools_then_returns_the_final_text(ctx):
    llm = FakeLLM(
        [
            response(call("ping")),
            ModelResponse(text="finished", tool_calls=(), items=()),
        ]
    )
    assert await loop_for(llm, PROFILE).run("go", ctx) == "finished"
    # The tool result was fed back before the second request.
    second = llm.requests[1]["transcript"]
    assert second[-1] == {"type": "function_call_output", "call_id": "c1", "output": "pong"}


async def test_parallel_calls_keep_their_order(ctx):
    llm = FakeLLM(
        [
            response(call("ping", "a"), call("ping", "b")),
            ModelResponse(text="done", tool_calls=(), items=()),
        ]
    )
    await loop_for(llm, PROFILE).run("go", ctx)
    outputs = [item["call_id"] for item in llm.requests[1]["transcript"] if isinstance(item, dict)
               and item.get("type") == "function_call_output"]
    assert outputs == ["a", "b"]


async def test_max_rounds_stops_the_loop(ctx):
    llm = FakeLLM([response(call("ping")) for _ in range(10)])
    profile = AgentProfile(name="tester", system_prompt="", max_rounds=2)
    result = await loop_for(llm, profile).run("go", ctx)
    assert result == "[tester] Reached max rounds limit: 2"
    # Two rounds, then the closing turn, which came back empty.
    assert len(llm.requests) == 3


async def test_an_agent_out_of_rounds_writes_a_closing_report(ctx):
    """The work is not lost behind a one-line stop notice."""
    llm = FakeLLM(
        [
            response(call("ping")),
            response(call("ping")),
            ModelResponse(text="Found FLAG{x} via /order/1", tool_calls=(), items=()),
        ]
    )
    profile = AgentProfile(name="tester", system_prompt="", max_rounds=2)
    result = await loop_for(llm, profile).run("go", ctx)

    assert result.startswith("[tester] Reached max rounds limit: 2\n\n")
    assert result.endswith("Found FLAG{x} via /order/1")
    closing = llm.requests[-1]
    assert closing["tools"] == []
    assert closing["transcript"][-1]["role"] == "user"
    assert "final report" in closing["transcript"][-1]["text"]


async def test_the_closing_turn_is_billed(ctx):
    llm = FakeLLM(
        [
            response(call("ping")),
            ModelResponse(text="report", tool_calls=(), items=(), usage={"total_tokens": 5}),
        ]
    )
    profile = AgentProfile(name="tester", system_prompt="", max_rounds=1)
    await loop_for(llm, profile).run("go", ctx)
    assert ctx.usage.summary().total_calls == 2


async def test_a_failed_closing_turn_falls_back_to_the_stop_notice(ctx):
    class FailingClose(FakeLLM):
        async def respond(self, **kwargs):
            if not kwargs["tools"]:
                raise LLMError("gateway down")
            return await super().respond(**kwargs)

    llm = FailingClose([response(call("ping"))])
    profile = AgentProfile(name="tester", system_prompt="", max_rounds=1)
    assert await loop_for(llm, profile).run("go", ctx) == "[tester] Reached max rounds limit: 1"


async def test_denied_tools_are_not_advertised(ctx):
    llm = FakeLLM([ModelResponse(text="ok", tool_calls=(), items=())])
    profile = AgentProfile(name="tester", system_prompt="", max_rounds=1, denied_tools=("secret",))
    await loop_for(llm, profile).run("go", ctx)
    assert [t.name for t in llm.requests[0]["tools"]] == ["ping"]


async def test_allowed_tools_restrict_the_subset(ctx):
    llm = FakeLLM([ModelResponse(text="ok", tool_calls=(), items=())])
    profile = AgentProfile(name="tester", system_prompt="", max_rounds=1, allowed_tools=("secret",))
    await loop_for(llm, profile).run("go", ctx)
    assert [t.name for t in llm.requests[0]["tools"]] == ["secret"]


async def test_every_round_is_billed_to_the_tracker(ctx):
    llm = FakeLLM(
        [
            ModelResponse(text="", tool_calls=(call("ping"),), items=(), usage={"total_tokens": 5}),
            ModelResponse(text="done", tool_calls=(), items=(), usage={"total_tokens": 3}),
        ]
    )
    await loop_for(llm, PROFILE).run("go", ctx)
    summary = ctx.usage.summary()
    assert summary.total_calls == 2
    assert summary.count_for("tester") == 2


async def test_the_system_prompt_opens_the_transcript(ctx):
    llm = FakeLLM([ModelResponse(text="ok", tool_calls=(), items=())])
    await loop_for(llm, PROFILE).run("scan me", ctx)
    transcript = llm.requests[0]["transcript"]
    assert transcript[0] == {"role": "developer", "text": "be brief"}
    assert transcript[1] == {"role": "user", "text": "scan me"}


# --- a tool call the gateway did not parse --------------------------------

#: What a model emits when its gateway fails to serialise the call into
#: `tool_calls`: the call, as prose, in the dialect the model was trained on.
AS_TEXT = "<tool_call><function=ping><parameter=x>1</parameter></function></tool_call>"


async def test_a_tool_call_sent_as_text_is_not_a_closing_answer(ctx):
    llm = FakeLLM(
        [
            ModelResponse(text=AS_TEXT, tool_calls=(), items=()),
            response(call("ping")),
            ModelResponse(text="done", tool_calls=(), items=()),
        ]
    )
    assert await loop_for(llm, PROFILE).run("go", ctx) == "done"
    assert len(llm.requests) == 3
    nudge = llm.requests[1]["transcript"][-1]
    assert nudge["role"] == "user"
    assert "`ping`" in nudge["text"]
    assert "<tool_call>" in nudge["text"]
    # The offending turn itself is not echoed back as the model's own.
    assert not any(AS_TEXT in str(item) for item in llm.requests[1]["transcript"][:-1])


async def test_a_dialect_it_will_not_drop_is_returned_flagged_unfinished(ctx):
    llm = FakeLLM(
        [
            ModelResponse(text=AS_TEXT, tool_calls=(), items=()),
            ModelResponse(text=f"still {AS_TEXT}", tool_calls=(), items=()),
        ]
    )
    text = await loop_for(llm, PROFILE).run("go", ctx)
    assert text.startswith("[tester] Stopped unfinished")
    # The text is handed back regardless: it holds the work nothing else kept.
    assert AS_TEXT in text
    # Asked once, then accepted: reminders cannot eat the budget.
    assert len(llm.requests) == 2


async def test_a_marker_without_a_tool_name_is_a_normal_answer(ctx):
    """Half the signal is not the signal: a report may quote a target's markup."""
    quoting = "I found `<function=` in the page's own inline script. Nothing exploitable."
    llm = FakeLLM([ModelResponse(text=quoting, tool_calls=(), items=())])
    assert await loop_for(llm, PROFILE).run("go", ctx) == quoting
    assert len(llm.requests) == 1


async def test_a_tool_name_without_a_marker_is_a_normal_answer(ctx):
    report = "### Scope and method\nI called ping on every endpoint."
    llm = FakeLLM([ModelResponse(text=report, tool_calls=(), items=())])
    assert await loop_for(llm, PROFILE).run("go", ctx) == report
    assert len(llm.requests) == 1


async def test_a_hidden_tool_name_does_not_count(ctx):
    """Only tools advertised to this profile make the match."""
    profile = AgentProfile(
        name="tester", system_prompt="", max_rounds=10, denied_tools=("secret",)
    )
    text = "<tool_call>secret</tool_call> is what the page's script calls."
    llm = FakeLLM([ModelResponse(text=text, tool_calls=(), items=())])
    assert await loop_for(llm, profile).run("go", ctx) == text


async def test_the_challenged_round_is_still_billed(ctx):
    llm = FakeLLM(
        [
            ModelResponse(text=AS_TEXT, tool_calls=(), items=(), usage={"total_tokens": 7}),
            ModelResponse(text="done", tool_calls=(), items=(), usage={"total_tokens": 2}),
        ]
    )
    await loop_for(llm, PROFILE).run("go", ctx)
    assert ctx.budget.used == 2
