"""The agent loop.

One implementation serves the main agent and both nested agents; they differ
only by their :class:`~mapta.application.prompts.AgentProfile` (system prompt,
round budget, tool subset).

An empty ``tool_calls`` is not proof that the model is finished. A gateway that
fails to parse its own model's tool call hands it back as prose, and reading
that as the closing answer ends the scan with the call never run. So a
tool-call-shaped answer is challenged once and, if the dialect persists, is
returned flagged as unfinished -- never silently as a closing report.

Running out of rounds is not a reason to lose the work either. An agent cut off
by the scan's budget or its own cap gets one last turn, with no tools, to write
its report from what it already has: otherwise a flag a nested agent found and
handed back vanishes behind a one-line "budget exhausted".
"""

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass

from ..domain import (
    JSONObject,
    LLMClient,
    LLMError,
    ModelResponse,
    ToolResult,
    ToolSpec,
    TranscriptItem,
)
from .prompts import AgentProfile
from .tools.base import ToolContext, ToolRegistry

__all__ = ["AgentLoop", "AgentRunner"]

logger = logging.getLogger(__name__)

#: Envelopes left in the answer when a model serialised a tool call into its
#: text instead of into ``tool_calls``. A marker alone is not enough to match:
#: an advertised tool name has to appear beside it.
_TOOL_CALL_MARKERS: tuple[str, ...] = (
    "<tool_call>",
    "</tool_call>",
    "<function=",
    "<function_call>",
    "<tool_use>",
    "[TOOL_CALLS]",
    "<|python_tag|>",
)

#: Said to a model whose tool call arrived as prose. It names the tools, because
#: the one thing the model must not conclude is that the work happened.
_UNPARSED_TOOL_CALL_NUDGE = (
    "Your last answer carried {names} as text ({marker}), not as a tool call. "
    "Nothing in it ran: only what arrives in the request's tool-calls field is "
    "executed, so no command was issued and no report was sent. Issue those calls "
    "again now, as real tool calls. Do not describe them, do not wrap them in tags, "
    "and do not treat this as your closing answer: the tools are still there."
)


#: Said to an agent whose rounds ran out, for its one closing turn.
_WRAP_UP_PROMPT = (
    "{reason} No more tools can run. Write your final report now, from what the "
    "conversation already holds: every confirmed finding with its evidence (exact "
    "requests, responses and any secret or flag string, quoted verbatim), what was "
    "attempted and not confirmed, and what was left untested. Do not request tools."
)


def _unparsed_tool_call(text: str, tools: Sequence[ToolSpec]) -> tuple[str, tuple[str, ...]]:
    """The marker and tool names in ``text``, when it holds a call nobody ran.

    Both halves are required. A marker alone matches a report quoting a
    target's own JavaScript; a tool name alone matches any closing report that
    mentions one. Together they are a round the gateway did not parse.
    """
    if not text:
        return "", ()
    marker = next((found for found in _TOOL_CALL_MARKERS if found in text), "")
    if not marker:
        return "", ()
    named = tuple(spec.name for spec in tools if spec.name in text)
    return (marker, named) if named else ("", ())


@dataclass(frozen=True, slots=True)
class AgentLoop:
    """Prompt the model, run the tools it asks for, repeat until it stops."""

    llm: LLMClient
    registry: ToolRegistry
    profile: AgentProfile

    async def run(
        self,
        instruction: str,
        ctx: ToolContext,
        *,
        metadata: JSONObject | None = None,
    ) -> str:
        """Drive the loop and return the model's final text.

        The loop ends when the model answers without requesting a tool, or when
        the profile's round budget is exhausted (``max_rounds=0`` = unlimited).
        """
        transcript: list[TranscriptItem] = [
            self.llm.developer_message(self.profile.system_prompt),
            self.llm.user_message(instruction),
        ]
        tools = self.registry.specs(
            include=self.profile.allowed_tools, exclude=self.profile.denied_tools
        )
        request_metadata = {"name": self.profile.name} | (metadata or {})

        rounds = 0
        #: Challenged once only: a model stuck in its own dialect must not be
        #: able to spend the whole budget being asked the same thing.
        challenged = False
        while True:
            if not ctx.budget.claim():
                logger.warning(
                    "[%s] scan round budget exhausted (%d rounds)",
                    self.profile.name, ctx.budget.total,
                )
                stop = (
                    f"[{self.profile.name}] The scan's round budget of "
                    f"{ctx.budget.total} is exhausted; stopping here."
                )
                # A loop that never ran a tool has nothing to report.
                if not rounds:
                    return stop
                return await self._wrap_up(ctx, transcript, request_metadata, stop)

            response = await self.llm.respond(
                transcript=transcript, tools=tools, metadata=request_metadata
            )
            ctx.usage.record(self.profile.name, response.usage)

            if response.truncated:
                logger.warning(
                    "[%s] answer truncated by the model's output limit (round %d)",
                    self.profile.name, rounds + 1,
                )

            if not response.tool_calls:
                marker, named = _unparsed_tool_call(response.text, tools)
                if marker and not challenged:
                    challenged = True
                    logger.warning(
                        "[%s] round %d serialised %s into its text (%s); asking "
                        "for it again as a tool call",
                        self.profile.name, rounds + 1, ", ".join(named), marker,
                    )
                    # The offending turn is deliberately not echoed back: putting
                    # the format in the conversation as the model's own is how it
                    # learns to produce it again.
                    transcript.append(
                        self.llm.user_message(
                            _UNPARSED_TOOL_CALL_NUDGE.format(
                                names=", ".join(f"`{name}`" for name in named),
                                marker=marker,
                            )
                        )
                    )
                    continue
                if marker:
                    logger.error(
                        "[%s] still serialising tool calls into its text after a "
                        "reminder (%s, %s); stopping unfinished",
                        self.profile.name, ", ".join(named), marker,
                    )
                    # The text still holds the work, so hand it back -- but never
                    # as a closing answer that reads like a finished scan.
                    return (
                        f"[{self.profile.name}] Stopped unfinished: the model kept "
                        f"writing tool calls ({', '.join(named)}) as text instead of "
                        "issuing them, so none of them ran.\n\n" + response.text
                    )
                logger.debug("[%s] finished after %d round(s)", self.profile.name, rounds)
                return response.text

            transcript.extend(response.items)
            logger.info(
                "[%s] executing %d tool call(s)", self.profile.name, len(response.tool_calls)
            )
            results = await self._execute_calls(ctx, response)
            transcript.extend(
                self.llm.tool_output(result.call_id, result.output) for result in results
            )

            rounds += 1
            if self.profile.max_rounds and rounds >= self.profile.max_rounds:
                logger.warning(
                    "[%s] reached max rounds limit: %d", self.profile.name, self.profile.max_rounds
                )
                stop = f"[{self.profile.name}] Reached max rounds limit: {self.profile.max_rounds}"
                return await self._wrap_up(ctx, transcript, request_metadata, stop)

    async def _wrap_up(
        self,
        ctx: ToolContext,
        transcript: list[TranscriptItem],
        metadata: JSONObject,
        stop: str,
    ) -> str:
        """One closing turn without tools, so the work done is not lost.

        It is taken past the budget on purpose: one turn per agent cut off, so
        the overrun is bounded by how deep the agents nest. The stop notice
        heads the answer, so whoever reads it knows the work was cut short.
        """
        transcript.append(self.llm.user_message(_WRAP_UP_PROMPT.format(reason=stop)))
        try:
            response = await self.llm.respond(
                transcript=transcript, tools=(), metadata=metadata
            )
        except LLMError:
            # The rounds already ran; failing the scan over its epilogue would
            # lose more than it saves.
            logger.exception("[%s] closing report request failed", self.profile.name)
            return stop
        ctx.usage.record(self.profile.name, response.usage)
        if not response.text.strip():
            logger.warning("[%s] closing report came back empty", self.profile.name)
            return stop
        logger.info("[%s] wrote its closing report after running out of rounds", self.profile.name)
        return f"{stop}\n\n{response.text}"

    async def _execute_calls(
        self, ctx: ToolContext, response: ModelResponse
    ) -> list[ToolResult]:
        """Run every requested tool concurrently, preserving call order."""
        async with asyncio.TaskGroup() as group:
            tasks = [
                group.create_task(self.registry.execute(ctx, call))
                for call in response.tool_calls
            ]
        return [task.result() for task in tasks]


@dataclass(frozen=True, slots=True)
class AgentRunner:
    """Resolves a profile by name and runs it. Injected into the tool context.

    This is what lets the ``sandbox_agent`` / ``validator_agent`` tools start a
    nested loop without the tools package importing :class:`AgentLoop`.
    """

    llm: LLMClient
    registry: ToolRegistry
    profiles: dict[str, AgentProfile]
    #: Bound once per scan by :meth:`bound_to`, since the context outlives nothing.
    ctx: ToolContext | None = None

    def bound_to(self, ctx: ToolContext) -> AgentRunner:
        """Return a copy tied to one scan's tool context."""
        return AgentRunner(
            llm=self.llm, registry=self.registry, profiles=self.profiles, ctx=ctx
        )

    async def __call__(self, profile: str, instruction: str, max_rounds: int) -> str:
        if self.ctx is None:
            raise RuntimeError("AgentRunner used before bound_to(ctx) was called")
        base = self.profiles[profile]
        loop = AgentLoop(
            llm=self.llm,
            registry=self.registry,
            profile=base.with_(max_rounds=max_rounds) if max_rounds else base,
        )
        return await loop.run(instruction, self.ctx)
