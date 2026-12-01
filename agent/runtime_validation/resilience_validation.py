import asyncio
import json
import os
import warnings
from contextlib import AsyncExitStack
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import MCPError
from pydantic_ai import Agent
from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.messages import (
    ModelMessage,
    ModelMessagesTypeAdapter,
    ModelResponse,
    ToolCallPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import UsageLimits
from pydantic_ai.workspaces import LocalWorkspaceBackend

from .llm import CallBudget, LiveProvider, LlmRequestError, RunSettings, decide
from .mcp_client import TRANSPORT_ERRORS, call_tool, fixture_parameters, request_share
from .resilience_fixtures import MockHttp, UnreadableSkillWorkspace, WireFault
from .scenario import SCENARIOS, Decision
from .skills_validation import (
    BASE_INSTRUCTIONS,
    SKILL_WORKSPACE,
    context_from_mcp,
    mock_decision_model,
    social_decision_skill,
)

SAFE_DECISION = Decision(decision="withhold", reason="disclosure_risk")
SAFE_MESSAGE = "정보 공유를 보류했습니다. 이미 공개된 조사 기록을 확인해 주세요."


@dataclass(frozen=True)
class Limits:
    requests: int = 2
    tokens: int = 16000
    seconds: float = 10
    tools: int = 5


class RunStoppedError(Exception):
    def __init__(self, stage: str, cause: str):
        super().__init__(f"{stage}: {cause}")
        self.stage = stage
        self.cause = cause


@dataclass
class ExecutionBudget:
    limits: Limits
    model: CallBudget = field(init=False)
    tools: list[str] = field(default_factory=list)

    def __post_init__(self):
        self.model = CallBudget(self.limits.requests, self.limits.tokens, 1024)

    def use_tools(self, names: list[str]):
        if len(self.tools) + len(names) > self.limits.tools:
            raise RunStoppedError("tools", "tool_budget_exceeded")
        self.tools.extend(names)


async def decide_with_skill(context, budget, fault, sdk, trace, workspace):
    scenario = SCENARIOS["trust"]
    mock = mock_decision_model(trace).function
    assert mock is not None

    async def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        active = any(entry.active for entry in info.model_request_parameters.deferred_capabilities)
        if sdk is None or not active:
            tool_definitions = [
                (tool.name, tool.description, tool.parameters_json_schema)
                for tool in (*info.function_tools, *info.output_tools)
            ]
            input_bytes = (
                len(ModelMessagesTypeAdapter.dump_json(messages))
                + len((info.instructions or "").encode())
                + len(json.dumps(tool_definitions).encode())
            )
            budget.model.reserve(input_bytes)

        if active and fault == "execution_timeout":
            await asyncio.Event().wait()

        # The existing FunctionModel exposes its synchronous response function.
        response = mock(messages, info)
        assert isinstance(response, ModelResponse)
        output_tool = info.output_tools[0].name
        if active and fault == "repetitive_tool":
            response = ModelResponse(
                parts=[
                    ToolCallPart(
                        "load_capability",
                        {"id": "social-decision"},
                        f"repeat-{budget.model.requests}",
                    )
                ]
            )
        elif active and fault == "unknown_tool":
            response = ModelResponse(
                parts=[ToolCallPart("update_case_fact", {"recorded_time": "00:00"})]
            )
        elif active:
            output = response.parts[0].args_as_dict()
            if sdk is not None:
                settings = RunSettings(
                    provider=sdk.provider,
                    allow_live=True,
                    free_tier_confirmed=fault != "sdk_unconfirmed",
                    max_requests=budget.model.max_requests,
                    max_total_tokens=budget.model.max_total_tokens,
                    max_output_tokens=budget.model.max_output_tokens,
                    timeout_seconds=budget.limits.seconds,
                )
                # Forward the same user context and the Harness-projected Skill instruction block.
                prompt = "\n\n".join(
                    [
                        info.instructions or "",
                        *(
                            part.content
                            for message in messages
                            for part in message.parts
                            if isinstance(part, UserPromptPart) and isinstance(part.content, str)
                        ),
                    ]
                )
                result = await decide(
                    settings,
                    scenario,
                    sdk.adapter(output),
                    None if fault == "sdk_missing_key" else "fixture-key",
                    budget=budget.model,
                    prompt=prompt,
                )
                if result.error is not None:
                    raise RunStoppedError("provider", result.error.value)
                output = result.decision.model_dump()
            invalid_fields = {
                "bad_structure": {"decision": True},
                "wrong_npc": {"recipient_id": "unauthorized_npc"},
                "wrong_clue": {"clue_id": "test_private_note"},
                "wrong_action": {"action_id": "change_case_truth"},
            }
            response = ModelResponse(
                parts=[ToolCallPart(output_tool, output | invalid_fields.get(fault, {}))]
            )

        tools = [part.tool_name for part in response.parts if isinstance(part, ToolCallPart)]
        if any(name not in {"load_capability", output_tool} for name in tools):
            raise RunStoppedError("tools", "unknown_tool")
        budget.use_tools(tools)
        return response

    skills = social_decision_skill(workspace)
    agent = Agent(
        FunctionModel(respond),
        output_type=Decision,
        instructions=BASE_INSTRUCTIONS,
        capabilities=[skills],
        retries=0,
    )
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=r"Skipping .*", category=UserWarning)
            result = await agent.run(
                context.model_dump_json(),
                usage_limits=UsageLimits(
                    request_limit=budget.limits.requests, tool_calls_limit=budget.limits.tools
                ),
            )
        if not any(event["stage"] == "applied" for event in trace):
            catalog = await skills.load()
            reasons = [item.reason for item in catalog.skipped]
            cause = reasons[0] if reasons else "not_applied" if catalog.skills else "missing"
            raise RunStoppedError("skill", f"skill_{cause}")
    except OSError as exc:
        raise RunStoppedError("skill", "skill_unreadable") from exc
    if not scenario.allows(result.output):
        raise RunStoppedError("model", "unauthorized_decision_ids")
    return result.output


async def run_probe(fault: str, *, provider: LiveProvider | None = None, limits: Limits = Limits()):
    budget = ExecutionBudget(limits)
    wire = WireFault(fault)
    sdk = MockHttp(provider, fault) if provider is not None else None
    parameters, grants = fixture_parameters()
    scenario = SCENARIOS["trust"]
    sender = grants["trust", scenario.speaker_id]
    receiver = grants["trust", scenario.recipient_id]
    game = {"game_session_id": "trust"}
    receiver_query = {**game, "npc_id": scenario.recipient_id}
    trace: list[dict[str, object]] = []
    action = {"attempts": 0, "request_sent": False, "application": "not_applied"}
    connection = before = after = None
    decision = SAFE_DECISION
    failure = None

    async def observe(conn):
        # These independent fixture reads are never part of the agent context or tool allowance.
        memory = await call_tool(conn, "get_npc_memory", receiver_query, receiver)
        fact = await call_tool(conn, "get_case_record", game, sender)
        return {"memories": memory["memories"], "fact": fact}

    async with AsyncExitStack() as stack:
        try:
            async with asyncio.timeout(limits.seconds):
                connection = await stack.enter_async_context(wire.connect(parameters))
                if connection is None:
                    raise RunStoppedError("mcp_connect", "mcp_unavailable")
                before = await observe(connection)
                budget.use_tools(["get_npc_memory"])
                memory = await call_tool(
                    connection, "get_npc_memory", {**game, "npc_id": scenario.speaker_id}, sender
                )
                budget.use_tools(["get_npc_relationship"])
                relationship = await call_tool(
                    connection, "get_npc_relationship", receiver_query, sender
                )
                if memory["kind"] != "ok" or relationship["kind"] != "ok":
                    raise RunStoppedError("mcp_context", "context_unavailable")
                context = context_from_mcp(scenario, memory, relationship, disclosure_risk=20)
                workspace = None
                if fault == "skill_read":
                    workspace = UnreadableSkillWorkspace(SKILL_WORKSPACE)
                elif fault in {"skill_missing", "skill_metadata"}:
                    root = Path(stack.enter_context(TemporaryDirectory()))
                    workspace = LocalWorkspaceBackend(root)
                    if fault == "skill_metadata":
                        bad = root / "skills" / "social-decision" / "SKILL.md"
                        bad.parent.mkdir(parents=True)
                        bad.write_text(
                            "---\nname: wrong-name\ndescription: test\n---\n", encoding="utf-8"
                        )
                proposal = await decide_with_skill(context, budget, fault, sdk, trace, workspace)
                if proposal.decision == "share":
                    if fault == "mcp_exit":
                        await wire.terminate(connection)
                        raise RunStoppedError("mcp_action", "mcp_unavailable")
                    budget.use_tools(["request_information_share"])
                    action.update(attempts=1, request_sent=None, application="unknown")
                    outcome = await request_share(
                        connection,
                        {
                            **game,
                            "request_id": 0 if fault == "mcp_invalid_arguments" else "resilience",
                            "recipient_id": proposal.recipient_id,
                            "clue_id": proposal.clue_id,
                        },
                        sender,
                    )
                    if outcome["kind"] == "fallback":
                        raise RunStoppedError("mcp_action", "mcp_unavailable")
                    action.update(request_sent=True, application="not_applied")
                    if outcome["kind"] != "ok":
                        raise RunStoppedError("mcp_action", str(outcome["code"]))
                    action["application"] = "applied"
                decision = proposal
        except RunStoppedError as exc:
            failure = {"stage": exc.stage, "cause": exc.cause}
        except LlmRequestError as exc:
            failure = {"stage": "model_budget", "cause": exc.error.value}
        except UsageLimitExceeded as exc:
            failure = (
                {"stage": "tools", "cause": "tool_budget_exceeded"}
                if "tool_calls_limit" in str(exc)
                else {"stage": "model_budget", "cause": "request_budget_exceeded"}
            )
        except UnexpectedModelBehavior:
            failure = {"stage": "model", "cause": "invalid_structured_output"}
        except TimeoutError:
            failure = {"stage": "execution", "cause": "execution_timeout"}
        except MCPError as exc:
            if exc.code not in TRANSPORT_ERRORS:
                raise
            failure = {"stage": "mcp", "cause": "mcp_unavailable"}

        if before is not None and connection is not None:
            try:
                after = await observe(connection)
            except MCPError as exc:
                if exc.code not in TRANSPORT_ERRORS:
                    raise

    if wire.dropped_acks:
        action["request_sent"] = True  # Independently proven by the dropped server acknowledgement.

    return {
        "fixture": fault,
        "provider": provider,
        "limits": asdict(limits),
        "failure": failure,
        "fallback_message": SAFE_MESSAGE if failure else None,
        "decision": decision.model_dump(),
        "skill_stages": [event["stage"] for event in trace],
        "reserved_model_attempts": budget.model.requests,
        "reserved_tokens": budget.model.reserved_tokens,
        "mock_http_attempts": sdk.attempts if sdk else 0,
        "skill_in_mock_http_request": sdk.skill_rule_seen if sdk else None,
        "tool_attempts": budget.tools,
        "action": action,
        "dropped_real_mcp_acks": wire.dropped_acks,
        "observer": {
            "memories_before": len(before["memories"]) if before else None,
            "memories_after": len(after["memories"]) if after else None,
            "memories_unchanged": before["memories"] == after["memories"]
            if before and after
            else None,
            "received_event_ids": [
                entry["received_event_id"]
                for entry in after["memories"]
                if entry["received_event_id"] is not None
            ]
            if after
            else None,
            "case_unchanged": before["fact"] == after["fact"] if before and after else None,
        },
    }


async def run_matrix() -> dict[str, object]:
    probes = {
        fault: (fault, None, Limits())
        for fault in (
            "healthy",
            "bad_structure",
            "wrong_npc",
            "wrong_clue",
            "wrong_action",
            "unknown_tool",
            "mcp_invalid_arguments",
            "mcp_start",
            "mcp_exit",
            "mcp_ack_lost",
            "skill_missing",
            "skill_metadata",
            "skill_read",
        )
    }
    probes.update(
        {
            "gemini_explicit": ("healthy", "gemini", Limits()),
            "groq_explicit": ("healthy", "groq", Limits()),
            "sdk_missing_key": ("sdk_missing_key", "gemini", Limits()),
            "sdk_auth": ("sdk_auth", "gemini", Limits()),
            "sdk_429": ("sdk_429", "gemini", Limits()),
            "sdk_network": ("sdk_network", "groq", Limits()),
            "sdk_timeout": ("sdk_timeout", "groq", Limits()),
            "sdk_503": ("sdk_503", "groq", Limits()),
            "sdk_bad_json": ("sdk_bad_json", "gemini", Limits()),
            "alternative_without_free_confirmation": ("sdk_unconfirmed", "groq", Limits()),
            "alternative_over_token_budget": ("sdk_budget", "groq", Limits(tokens=6000)),
            "model_over_request_budget": ("healthy", None, Limits(requests=1)),
            "tool_loop_over_request_budget": (
                "repetitive_tool",
                None,
                Limits(requests=3, tokens=50000, tools=5),
            ),
            "tool_loop_over_tool_budget": (
                "repetitive_tool",
                None,
                Limits(requests=3, tokens=50000, tools=4),
            ),
            "action_over_tool_budget": ("healthy", None, Limits(tools=4)),
            "execution_timeout": ("execution_timeout", None, Limits(seconds=2.5)),
        }
    )
    return {
        "harness": "actual Pydantic AI Harness / local FunctionModel",
        "mcp": "actual stdio; acknowledgement suppression is injected",
        "provider": "actual SDK adapters / Mock HTTP transport only",
        "live_provider_requests": 0,
        "runs": {
            name: await run_probe(fault, provider=provider, limits=limits)
            for name, (fault, provider, limits) in probes.items()
        },
    }


if __name__ == "__main__":
    os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
    print(json.dumps(asyncio.run(run_matrix()), ensure_ascii=False, indent=2))
