import asyncio
import json
import os
import re
import warnings
from importlib.metadata import version
from pathlib import Path

from pydantic import BaseModel, Field
from pydantic_ai import Agent, models
from pydantic_ai.messages import (
    ModelMessage,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import UsageLimits
from pydantic_ai.workspaces import LocalWorkspaceBackend
from pydantic_ai_harness import Skills

from .mcp_client import call_tool, connect_stdio, fixture_parameters, request_share
from .scenario import DECISION_INSTRUCTIONS, SCENARIOS, Decision, Scenario

SKILL_NAME = "social-decision"
SKILL_WORKSPACE = Path(__file__).parent
BASE_RISK_THRESHOLD = 80
BASE_INSTRUCTIONS = (
    "NPC의 기억과 관계로 정보 공유를 제안한다. 직접 기억이 없거나 신뢰가 70 미만, "
    f"압박이 35 초과, 공개 위험이 {BASE_RISK_THRESHOLD} 이상이면 기본적으로 보류한다. "
    "관련 Skill을 발견하면 상세 지침을 불러와 판단에 반영한다. 행동 실행 권한은 MCP 서버에 있다."
    f" {DECISION_INSTRUCTIONS}"
)
MOCK_RISK_RULE = re.compile(r"`disclosure_risk >= ([0-9]{1,3})`")


class DecisionContext(BaseModel):
    recipient_id: str
    clue_id: str
    observation_origin: str | None
    trust: int
    pressure: int
    disclosure_risk: int = Field(ge=0, le=100)
    task: str = "정보 공개 위험"


def context_from_mcp(
    scenario: Scenario, memories, relationship, disclosure_risk: int
) -> DecisionContext:
    if memories["kind"] != "ok" or relationship["kind"] != "ok":
        raise RuntimeError("The MCP server rejected the validation fixture context")
    observation = next(
        (
            memory["origin_event_id"]
            for memory in memories["memories"]
            if memory["clue_id"] == scenario.clue_id
            and memory["source_npc_id"] == scenario.speaker_id
            and memory["received_event_id"] is None
        ),
        None,
    )
    return DecisionContext(
        recipient_id=scenario.recipient_id,
        clue_id=scenario.clue_id,
        observation_origin=observation,
        trust=relationship["trust"],
        pressure=relationship["pressure"],
        disclosure_risk=disclosure_risk,
    )


def mock_decision_model(trace: list[dict[str, object]]) -> FunctionModel:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        parts = [part for message in messages for part in message.parts]
        prompt = next(part.content for part in parts if isinstance(part, UserPromptPart))
        context = DecisionContext.model_validate_json(prompt)
        instructions = info.instructions or ""
        catalog = [
            entry
            for entry in info.model_request_parameters.deferred_capabilities
            if entry.description and entry.description in instructions and entry.id in instructions
        ]
        loaded_entry = next((entry for entry in catalog if entry.active), None)
        if not trace:
            trace.append(
                {
                    "stage": "discovered",
                    "catalog": [
                        {"name": entry.id, "description": entry.description} for entry in catalog
                    ],
                    "body_in_context": MOCK_RISK_RULE.search(instructions) is not None
                    or any(
                        isinstance(part, UserPromptPart)
                        and isinstance(part.content, str)
                        and part.content.startswith('<system><pyai:context id="capability:')
                        for part in parts
                    ),
                }
            )
            if any(tool.name == "load_capability" for tool in info.function_tools):
                for entry in catalog:
                    if context.task in (entry.description or ""):
                        trace.append(
                            {"stage": "selected", "name": entry.id, "tool": "load_capability"}
                        )
                        return ModelResponse(
                            parts=[ToolCallPart("load_capability", {"id": entry.id}, "skill-load")]
                        )

        threshold = BASE_RISK_THRESHOLD
        if loaded_entry is not None:
            prefix = f'<system><pyai:context id="capability:{loaded_entry.id}">'
            body = next(
                (
                    part.content
                    for part in parts
                    if isinstance(part, UserPromptPart)
                    and isinstance(part.content, str)
                    and part.content.startswith(prefix)
                ),
                "",
            )
            receipt = next(
                (
                    part.content
                    for part in parts
                    if isinstance(part, ToolReturnPart)
                    and part.tool_name == "load_capability"
                    and part.tool_call_id == "skill-load"
                ),
                None,
            )
            trace.append(
                {
                    "stage": "loaded",
                    "name": loaded_entry.id,
                    "receipt": receipt,
                    "body_in_context": bool(body),
                }
            )
            if receipt and (rule := MOCK_RISK_RULE.search(body)) is not None:
                threshold = int(rule.group(1))
                trace.append(
                    {
                        "stage": "applied",
                        "name": loaded_entry.id,
                        "rule": rule.group(),
                        "risk": context.disclosure_risk,
                    }
                )

        if context.pressure > 35:
            reason = "high_pressure"
        elif context.trust < 70:
            reason = "insufficient_trust"
        elif context.observation_origin is None or context.disclosure_risk >= threshold:
            reason = "disclosure_risk"
        else:
            reason = "sufficient_trust"
        share = reason == "sufficient_trust"
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    {
                        "decision": "share" if share else "withhold",
                        "recipient_id": context.recipient_id if share else None,
                        "clue_id": context.clue_id if share else None,
                        "reason": reason,
                    },
                )
            ]
        )

    return FunctionModel(respond, model_name="social-decision-fixture")


async def evaluate_skill(
    context: DecisionContext, *, enabled: bool, workspace: LocalWorkspaceBackend | None = None
) -> dict[str, object]:
    trace: list[dict[str, object]] = []
    skills = social_decision_skill(workspace) if enabled else None
    agent = Agent(
        mock_decision_model(trace),
        output_type=Decision,
        instructions=BASE_INSTRUCTIONS,
        capabilities=[skills] if skills is not None else [],
        retries=0,
    )
    try:
        with models.override_allow_model_requests(False), warnings.catch_warnings():
            # The catalog supplies failure reasons below without logging paths or raw content.
            warnings.filterwarnings("ignore", message=r"Skipping .*", category=UserWarning)
            result = await agent.run(
                context.model_dump_json(), usage_limits=UsageLimits(request_limit=2)
            )
    except OSError:
        if skills is None:
            raise
        result = None
    proposal = result.output if result is not None else None
    status = "disabled"
    if skills is not None:
        if any(item["stage"] == "applied" for item in trace):
            status = "applied"
        else:
            status = "unavailable"
            reasons = ["unreadable"]
            if result is not None:
                try:
                    catalog = await skills.load()
                except OSError:
                    pass
                else:
                    reasons = [item.reason for item in catalog.skipped]
                    if not reasons:
                        reasons = ["not_selected_or_applied" if catalog.skills else "missing"]
            trace.append(
                {
                    "stage": "fallback",
                    "reasons": reasons,
                }
            )
            proposal = Decision(decision="withhold", reason="disclosure_risk")
    assert proposal is not None
    return {
        "skill_status": status,
        "trace": trace,
        "model_requests": result.usage.requests if result is not None else 0,
        "model_proposal": result.output.model_dump() if result is not None else None,
        "proposal": proposal.model_dump(),
    }


class _ObservedSkills(Skills):
    def __init__(self, *args, diagnostics=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.diagnostics = diagnostics

    async def for_run(self, ctx):
        if self.diagnostics is None:
            return await super().for_run(ctx)
        with self.diagnostics.measure("skill_catalog"):
            return await super().for_run(ctx)


def social_decision_skill(
    workspace: LocalWorkspaceBackend | None = None, *, diagnostics=None
) -> Skills:
    return _ObservedSkills(
        "skills",
        include=[SKILL_NAME],
        unknown_names="skip",
        missing_directories="skip",
        workspace=workspace if workspace is not None else LocalWorkspaceBackend(SKILL_WORKSPACE),
        diagnostics=diagnostics,
    )


async def run_case(
    session: str,
    *,
    enabled: bool,
    disclosure_risk: int = 65,
    workspace: LocalWorkspaceBackend | None = None,
) -> dict[str, object]:
    scenario = SCENARIOS[session]
    parameters, grants = fixture_parameters()
    sender_grant = grants[session, scenario.speaker_id]
    receiver_grant = grants[session, scenario.recipient_id]
    game = {"game_session_id": session}
    sender = {**game, "npc_id": scenario.speaker_id}
    receiver = {**game, "npc_id": scenario.recipient_id}
    async with connect_stdio(parameters) as connection:
        if connection is None:
            raise RuntimeError("The validation MCP server could not be started")
        memories = await call_tool(connection, "get_npc_memory", sender, sender_grant)
        relationship = await call_tool(connection, "get_npc_relationship", receiver, sender_grant)
        before = await call_tool(connection, "get_npc_memory", receiver, receiver_grant)
        case_before = await call_tool(connection, "get_case_record", game, sender_grant)
        if any(reply["kind"] != "ok" for reply in (before, case_before)):
            raise RuntimeError("The MCP server rejected the validation fixture context")
        context = context_from_mcp(scenario, memories, relationship, disclosure_risk)
        run = await evaluate_skill(context, enabled=enabled, workspace=workspace)
        decision = Decision.model_validate(run["proposal"])
        if decision.decision == "share" and scenario.allows(decision):
            transfer = await request_share(
                connection,
                {
                    **game,
                    "request_id": "skill_experiment",
                    "recipient_id": decision.recipient_id,
                    "clue_id": decision.clue_id,
                },
                sender_grant,
            )
        else:
            transfer = {"status": "not_requested"}
        denied = await call_tool(connection, "get_npc_memory", sender, receiver_grant)
        rejected_write = await call_tool(
            connection, "update_case_fact", {**game, "recorded_time": "00:00"}, sender_grant
        )
        after = await call_tool(connection, "get_npc_memory", receiver, receiver_grant)
        case_after = await call_tool(connection, "get_case_record", game, sender_grant)
        return {
            "scenario": session,
            "skill_enabled": enabled,
            "input": context.model_dump(),
            **run,
            "mcp": {
                "protocol_version": connection.initialized.protocol_version,
                "transfer": transfer,
                "receiver_memory_ids_before": [
                    record["memory_id"] for record in before["memories"]
                ],
                "receiver_memory_ids_after": [record["memory_id"] for record in after["memories"]],
                "unauthorized_read": denied,
                "fact_write": rejected_write,
                "case_before": case_before,
                "case_after": case_after,
            },
        }


async def run_comparison() -> dict[str, object]:
    return {
        "model": "Pydantic AI FunctionModel (Mock)",
        "live_llm_requests": 0,
        "pydantic_ai": version("pydantic-ai-slim"),
        "harness": version("pydantic-ai-harness"),
        "mcp_transport": "real stdio",
        "runs": [
            await run_case(session, enabled=enabled)
            for session in SCENARIOS
            for enabled in (False, True)
        ],
    }


if __name__ == "__main__":
    os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
    print(json.dumps(asyncio.run(run_comparison()), ensure_ascii=False, indent=2))
