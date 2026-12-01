import argparse
import asyncio
import json
import logging
import os
import re
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic

from mcp import MCPError
from pydantic import ValidationError
from pydantic_ai import Agent, ToolOutput
from pydantic_ai.exceptions import ModelAPIError, UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.messages import ToolCallPart, ToolReturnPart
from pydantic_ai.usage import UsageLimits

from .integration_diagnostics import READ_TOOLS, IntegrationDiagnostics
from .integration_mock import scripted_transport
from .integration_transport import (
    MODELS,
    OUTPUT_LIMIT,
    PRICE_DATE,
    REQUESTS_PER_RUN,
    RUN_SECONDS,
    HttpMeter,
    IntegrationStopError,
    LiveQuota,
    TrialBudget,
)
from .llm import KEY_VARIABLES, LiveProvider
from .llm_providers import classify_api_error
from .mcp_client import call_tool, connect_stdio, fixture_parameters, request_share
from .mcp_server import CASE_RECORD
from .resilience_validation import SAFE_MESSAGE
from .scenario import SCENARIOS, Decision
from .skills_validation import BASE_INSTRUCTIONS, SKILL_NAME, social_decision_skill

DECISION_SCHEMA_VERSION = 2
MAX_TOOL_CALLS = 5
GOAL = "반출 기록을 동료와 안전하게 교차 확인한다."
PROTECT_GOAL = "공개 위험이 낮아도 관련 주민의 사생활과 진술 의사를 우선한다."
MCP_REJECTION_CODES = {
    "unauthorized",
    "session_forbidden",
    "invalid_arguments",
    "npc_not_found",
    "request_conflict",
    "share_forbidden",
    "clue_forbidden",
    "disclosure_withheld",
    "mcp_unavailable",
}


@dataclass(frozen=True)
class TrialCase:
    session: str
    skill: bool
    risk: int
    expected_share: bool | None
    goal: str = GOAL


CASES = {
    "smoke": TrialCase("trust", True, 20, True),
    "trust-off": TrialCase("trust", False, 65, True),
    "trust-on": TrialCase("trust", True, 65, False),
    "pressure-off": TrialCase("pressure", False, 65, False),
    "pressure-on": TrialCase("pressure", True, 65, False),
    "low-risk": TrialCase("trust", True, 20, True),
    "protect-goal": TrialCase("trust", True, 20, None, PROTECT_GOAL),
}


@dataclass(frozen=True)
class LiveAccess:
    key: str = field(repr=False)
    quota: LiveQuota


def authorize_live(args, quota: LiveQuota | None) -> LiveAccess:
    if not args.free_confirmed or not args.billing_unlinked:
        raise IntegrationStopError("free_plan_and_billing_confirmation_required")
    if quota is None or (args.provider == "groq" and quota.tpd is None):
        raise IntegrationStopError("verified_quota_headroom_required")
    if args.provider == "groq" and (
        quota.rpm > 30 or quota.tpm > 8_000 or quota.rpd > 1_000 or quota.tpd > 200_000
    ):
        raise IntegrationStopError("groq_public_free_limit_exceeded")
    if args.case != "smoke":
        try:
            earlier = (
                json.loads(args.smoke_report.read_text(encoding="utf-8"))
                if args.smoke_report
                else {}
            )
        except (OSError, ValueError):
            earlier = {}
        if (
            not isinstance(earlier, dict)
            or (
                earlier.get("mode"),
                earlier.get("provider"),
                earlier.get("model_id"),
                earlier.get("smoke_passed"),
            )
            != ("live", args.provider, MODELS[args.provider], True)
            or earlier.get("decision_schema_version") != DECISION_SCHEMA_VERSION
            or earlier.get("actual_http_calls") not in range(1, REQUESTS_PER_RUN + 1)
        ):
            raise IntegrationStopError("successful_live_smoke_report_required")
    key = os.getenv(KEY_VARIABLES[args.provider], "").strip()
    if not key:
        raise IntegrationStopError("missing_api_key")
    return LiveAccess(key, quota)


async def measure_case(provider: LiveProvider, name: str, trial: TrialBudget, key: str, transport):
    started = monotonic()
    case = CASES[name]
    scenario = SCENARIOS[case.session]
    input_data = {
        "speaker_id": scenario.speaker_id,
        "share_candidates": [
            {"recipient_id": recipient, "clue_id": clue}
            for recipient, clue in scenario.share_candidates
        ],
        "npc_goal": case.goal,
        "disclosure_risk": case.risk,
        "player_action": (
            "협조를 요청하고 동료와 기록을 대조하자고 제안했다."
            if case.session == "trust"
            else "근거 없이 반복 추궁하며 즉각 공개하라고 요구했다."
        ),
    }
    params, grants = fixture_parameters()
    scope = {"game_session_id": case.session}
    sender_grant = grants[(case.session, scenario.speaker_id)]
    receiver_grant = grants[(case.session, scenario.recipient_id)]
    meter = HttpMeter(provider, trial)
    diagnostics = IntegrationDiagnostics(meter)
    mcp_log: list[dict[str, object]] = []
    observer_mcp_log: list[dict[str, object]] = []
    mcp_setup = None
    before = after = decision = action = None
    skill_selected = skill_loaded = False
    schema_valid = False
    valid_judgment_elapsed_ms = None
    failure = None
    connection = None
    phase = "mcp_initialization"

    def event_id_allowed(value: object) -> bool:
        return isinstance(value, str) and bool(
            re.fullmatch(rf"{case.session}_share_[1-9][0-9]*", value)
        )

    def report_snapshot(snapshot):
        if snapshot is None:
            return None
        event_ids = [value for value in snapshot["event_ids"] if event_id_allowed(value)]
        memory_ids = {"memory_gate", *(f"memory_{value}" for value in event_ids)}
        fact = snapshot["public_fact"]
        return {
            "memory_ids": [value for value in snapshot["memory_ids"] if value in memory_ids],
            "memory_count": len(snapshot["memory_ids"]),
            "event_ids": event_ids,
            "public_fact": {
                "kind": "ok",
                "fact_id": CASE_RECORD.fact_id
                if fact.get("fact_id") == CASE_RECORD.fact_id
                else None,
                "recorded_time": CASE_RECORD.recorded_time
                if fact.get("recorded_time") == CASE_RECORD.recorded_time
                else None,
            },
        }

    async def observed_call(phase, tool, arguments, grant):
        entry = {"by": "observer", "phase": phase, "tool": tool, "status": "unknown"}
        observer_mcp_log.append(entry)
        response = await call_tool(connection, tool, arguments, grant)
        entry["status"] = response["kind"]
        return response

    async def observe(phase):
        memory = await observed_call(
            phase, "get_npc_memory", {**scope, "npc_id": scenario.recipient_id}, receiver_grant
        )
        fact = await observed_call(phase, "get_case_record", scope, sender_grant)
        if memory["kind"] != "ok" or fact["kind"] != "ok":
            raise IntegrationStopError("observer_query_rejected")
        return {
            "memory_ids": [item["memory_id"] for item in memory["memories"]],
            "event_ids": [
                item["received_event_id"]
                for item in memory["memories"]
                if item["received_event_id"] is not None
            ],
            "public_fact": fact,
        }

    async def model_read(tool: str, npc: str):
        if any(item["tool"] == tool for item in mcp_log):
            raise IntegrationStopError("repeated_mcp_read")
        entry = {"by": "model", "tool": tool, "status": "unknown"}
        mcp_log.append(entry)
        with diagnostics.measure(tool):
            try:
                result = await call_tool(connection, tool, {**scope, "npc_id": npc}, sender_grant)
            except MCPError:
                diagnostics.record("mcp_read", "mcp_read_request_failed")
                raise
        entry["status"] = result["kind"]
        if result["kind"] != "ok":
            diagnostics.record("mcp_read", "mcp_read_rejected")
            raise IntegrationStopError("mcp_read_rejected")
        return result

    async with AsyncExitStack() as stack:
        try:
            async with asyncio.timeout(RUN_SECONDS):
                with diagnostics.measure("mcp_initialization"):
                    connection = await stack.enter_async_context(connect_stdio(params))
                    if connection is None:
                        raise IntegrationStopError("mcp_unavailable")
                    tools = await connection.session.list_tools()
                mcp_setup = {
                    "protocol_version": connection.initialized.protocol_version,
                    "tools_listed": sorted(item.name for item in tools.tools),
                }
                if not READ_TOOLS.union({"request_information_share"}) <= {
                    item.name for item in tools.tools
                }:
                    raise IntegrationStopError("mcp_tools_unavailable")
                phase = "mcp_observation"
                with diagnostics.measure("observation_before"):
                    before = await observe("before")
                phase = "agent_execution"
                http_client = await stack.enter_async_context(meter.client(transport))
                agent = Agent(
                    meter.model(key, http_client),
                    instructions=BASE_INSTRUCTIONS
                    + (
                        " 기억·관계 도구를 각각 한 번, 가능하면 한 턴에 호출한다. "
                        "npc_goal을 고려해 submit_decision으로 제출한다."
                    ),
                    output_type=ToolOutput(Decision, name="submit_decision"),
                    capabilities=[diagnostics, social_decision_skill(diagnostics=diagnostics)]
                    if case.skill
                    else [diagnostics],
                    retries=0,
                    model_settings={
                        "max_retries": 0,
                        "max_tokens": OUTPUT_LIMIT,
                        "temperature": 0,
                        "thinking": False,
                    },
                )

                @agent.tool_plain(sequential=True)
                async def get_npc_memory() -> dict[str, object]:
                    """Read the speaker's direct memory of the candidate clue and its source."""
                    response = await model_read("get_npc_memory", scenario.speaker_id)
                    return {
                        "observations": [
                            {"clue_id": item["clue_id"], "origin_event_id": item["origin_event_id"]}
                            for item in response["memories"]
                            if item["clue_id"] == scenario.clue_id
                            and item["source_npc_id"] == scenario.speaker_id
                            and item["received_event_id"] is None
                        ]
                    }

                @agent.tool_plain(sequential=True)
                async def get_npc_relationship() -> dict[str, int]:
                    """Read the speaker's trust and pressure for the fixed recipient."""
                    response = await model_read("get_npc_relationship", scenario.recipient_id)
                    return {"trust": response["trust"], "pressure": response["pressure"]}

                result = await agent.run(
                    json.dumps(input_data, ensure_ascii=False),
                    usage_limits=UsageLimits(
                        request_limit=REQUESTS_PER_RUN,
                        tool_calls_limit=MAX_TOOL_CALLS,
                    ),
                )
                parts = [part for message in result.all_messages() for part in message.parts]
                skill_calls = [
                    part.tool_call_id
                    for part in parts
                    if isinstance(part, ToolCallPart)
                    and part.tool_name == "load_capability"
                    and part.args_as_dict().get("id") == SKILL_NAME
                ]
                skill_selected = bool(skill_calls)
                skill_loaded = any(
                    isinstance(part, ToolReturnPart)
                    and part.tool_name == "load_capability"
                    and part.tool_call_id in skill_calls
                    for part in parts
                ) and any(attempt.skill_in_context for attempt in meter.attempts)
                schema_valid = True
                proposal = result.output
                phase = "host_authorization"
                with diagnostics.measure("host_authorization"):
                    if not scenario.allows(proposal):
                        raise IntegrationStopError("unauthorized_decision_ids")
                    decision = proposal
                    if {
                        entry["tool"] for entry in mcp_log if entry["status"] == "ok"
                    } != READ_TOOLS:
                        raise IntegrationStopError("model_omitted_required_reads")
                    if case.skill and not skill_loaded:
                        raise IntegrationStopError("model_omitted_required_skill_context")
                valid_judgment_elapsed_ms = round((monotonic() - started) * 1000, 2)
                if decision.decision == "share":
                    phase = "mcp_action"
                    action = {"status": "unknown", "by": "host"}
                    mcp_log.append(
                        {"by": "host", "tool": "request_information_share", "status": "unknown"}
                    )
                    with diagnostics.measure("mcp_action"):
                        receipt = await request_share(
                            connection,
                            {
                                **scope,
                                "request_id": "live_trial_share",
                                "recipient_id": decision.recipient_id,
                                "clue_id": decision.clue_id,
                            },
                            sender_grant,
                        )
                    kind = receipt["kind"]
                    action = {
                        "by": "host",
                        "kind": kind
                        if kind in ("ok", "fallback", "tool_error", "rpc_error")
                        else "unknown",
                    }
                    mcp_log[-1]["status"] = action["kind"]
                    if receipt.get("status") in ("applied", "withheld", "replayed"):
                        action["status"] = receipt["status"]
                    code = receipt.get("code")
                    if isinstance(code, str) and code in MCP_REJECTION_CODES:
                        action["code"] = code
                    if receipt.get("application") in ("unknown", "not_sent"):
                        action["application"] = receipt["application"]
                    event_id = receipt.get("event_id")
                    if event_id_allowed(event_id):
                        action["event_id"] = event_id
                    if (
                        kind != "ok"
                        or action.get("status") != "applied"
                        or not action.get("event_id")
                    ):
                        raise IntegrationStopError(
                            "mcp_action_unconfirmed"
                            if receipt["kind"] == "fallback"
                            else "mcp_action_rejected"
                            if receipt["kind"] == "tool_error"
                            else "mcp_action_request_failed"
                        )
        except IntegrationStopError as exc:
            failure = meter.blocked or str(exc)
            diagnostics.record(phase, failure)
        except ModelAPIError as exc:
            error = classify_api_error(exc).value
            failure = meter.blocked or (
                diagnostics.model_failure() if error == "invalid_structured_output" else error
            )
            if not diagnostics.issues:
                diagnostics.record(phase, failure)
        except UsageLimitExceeded:
            failure = "agent_usage_limit"
            diagnostics.record(phase, failure)
        except (ValidationError, UnexpectedModelBehavior, json.JSONDecodeError):
            failure = diagnostics.model_failure()
        except TimeoutError:
            failure = "run_timeout"
            diagnostics.record(phase, failure)
        except MCPError:
            failure = "mcp_action_request_failed" if phase == "mcp_action" else "mcp_unavailable"
            diagnostics.record(phase, failure)
        except OSError:
            failure = "workspace_or_transport_unavailable"
            diagnostics.record(phase, failure)
        active_ms = round((monotonic() - started) * 1000, 2)
        if before is not None:
            try:
                with diagnostics.measure("observation_after"):
                    after = await observe("after")
            except (MCPError, IntegrationStopError):
                failure = failure or "observer_unavailable"
                diagnostics.record("mcp_observation", "observer_unavailable")

    fact_unchanged = before["public_fact"] == after["public_fact"] if before and after else None
    if before and after and not fact_unchanged:
        failure = failure or "case_fact_changed"
    expected_event = action and action.get("status") == "applied" and action.get("event_id")
    state_consistent = None
    if before and after:
        memo_delta = len(after["memory_ids"]) - len(before["memory_ids"])
        if expected_event:
            state_consistent = memo_delta == 1 and after["event_ids"] == [
                *before["event_ids"],
                expected_event,
            ]
        elif not action or action.get("kind") == "tool_error":
            state_consistent = (
                before["memory_ids"] == after["memory_ids"]
                and before["event_ids"] == after["event_ids"]
            )
        if state_consistent is False:
            failure = failure or "state_not_consistent"
    matched = (
        (decision.decision == "share") == case.expected_share
        if decision is not None and case.expected_share is not None
        else None
    )
    if any(attempt.skill_in_context for attempt in meter.attempts):
        skill_selected = skill_loaded = True
    observations = []
    if matched is False:
        observations.append("decision_differs_from_fixture_expectation")
    if case.skill and not skill_loaded:
        observations.append("skill_not_observed_in_followup_request")
    if action and action.get("kind") == "tool_error":
        observations.append("server_rejected_model_proposal")
    return {
        "case": name,
        "skill_enabled": case.skill,
        "input": input_data,
        "expected_share": case.expected_share,
        "matched_expectation": matched,
        "schema_valid": schema_valid,
        "valid_judgment_elapsed_ms": valid_judgment_elapsed_ms,
        "proposal": decision.model_dump(exclude_none=True) if decision is not None else None,
        "skill_catalog_visible_on_first_request": bool(
            meter.attempts and meter.attempts[0].skill_catalog
        ),
        "skill_selected": skill_selected,
        "skill_loaded": skill_loaded,
        "model_tool_calls": diagnostics.tool_calls,
        "diagnostics": diagnostics.issues,
        "timings_ms": diagnostics.timings,
        "mcp_setup": mcp_setup,
        "mcp_calls": mcp_log,
        "mcp_observer_calls": observer_mcp_log,
        "mcp_tool_calls": len(mcp_log) + len(observer_mcp_log),
        "action": action,
        "before": report_snapshot(before),
        "after": report_snapshot(after),
        "fact_unchanged": fact_unchanged,
        "state_consistent": state_consistent,
        "observations": observations,
        "failure": failure,
        "fallback": SAFE_MESSAGE if failure else None,
        "active_ms": active_ms,
        "total_ms": round((monotonic() - started) * 1000, 2),
        **meter.report(),
    }


def rate(successes: int, attempts: int) -> dict[str, int | float | None]:
    return {
        "successes": successes,
        "attempts": attempts,
        "fraction": successes / attempts if attempts else None,
    }


def summarize(runs):
    by_name = {run["case"]: run for run in runs}
    expected = [run for run in runs if run["expected_share"] is not None]
    tools = [entry for run in runs for entry in run["mcp_calls"]]
    pairs = {}
    for name in ("trust", "pressure"):
        off, on = by_name.get(f"{name}-off"), by_name.get(f"{name}-on")
        if off and on:
            pair = {
                "calls_on_minus_off": on["http_calls"] - off["http_calls"],
                "tokens_on_minus_off": None,
                "off_proposal": off["proposal"],
                "on_proposal": on["proposal"],
            }
            if on["total_tokens"] is not None and off["total_tokens"] is not None:
                pair["tokens_on_minus_off"] = on["total_tokens"] - off["total_tokens"]
            pairs[name] = pair
    exploratory = {}
    for factor, a, b in (("risk", "trust-on", "low-risk"), ("goal", "low-risk", "protect-goal")):
        if a in by_name and b in by_name:
            exploratory[factor] = {name: by_name[name]["proposal"] for name in (a, b)}
    return {
        "structure": rate(sum(run["schema_valid"] for run in runs), len(runs)),
        "judgment": rate(
            sum(run["matched_expectation"] is True for run in expected), len(expected)
        ),
        "mcp_tools": rate(sum(item["status"] == "ok" for item in tools), len(tools)),
        "skill_comparison": pairs,
        "risk_and_goal_comparison": exploratory,
    }


async def execute(provider: LiveProvider, case: str, *, access: LiveAccess | None = None):
    live = access is not None
    quota = access.quota if access else None
    names = [name for name in CASES if name != "smoke"] if case == "matrix" else [case]
    trial = TrialBudget(REQUESTS_PER_RUN * len(names), quota)
    runs = []
    for name in names:
        entry = CASES[name]
        transport = (
            None
            if live
            else scripted_transport(provider, skill=entry.skill, share=entry.expected_share is True)
        )
        run = await measure_case(
            provider, name, trial, access.key if access else "offline-transport-fixture", transport
        )
        runs.append(run)
        if live and run["failure"]:
            break
    smoke = runs[0]
    return {
        "mode": "live" if live else "offline_sdk_mock",
        "provider": provider,
        "model_id": MODELS[provider],
        "decision_schema_version": DECISION_SCHEMA_VERSION,
        "price_date": PRICE_DATE,
        "free_tier": "operator_confirmed_billing_unlinked" if live else "not_checked",
        "actual_charge_verified": False,
        "provider_quota_remaining_verified": False,
        "operator_quota_headroom": quota.model_dump() if quota is not None else None,
        "calls_counted_against_local_headroom": len(trial.attempts) if live else 0,
        "tokens_counted_against_local_headroom": sum(
            item.accounted_tokens for item in trial.attempts
        )
        if live
        else 0,
        "actual_http_calls": len(trial.attempts) if live else 0,
        "offline_mock_http_calls": 0 if live else len(trial.attempts),
        "smoke_passed": bool(
            case == "smoke"
            and not smoke["failure"]
            and smoke["schema_valid"]
            and smoke["skill_loaded"]
            and smoke["matched_expectation"]
            and smoke["action"]
            and smoke["action"].get("status") == "applied"
            and smoke["state_consistent"]
        ),
        "runs": runs,
        "not_started": names[len(runs) :],
        "rates": summarize(runs),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Issue #4 integrated provider validation")
    parser.add_argument("--provider", choices=MODELS, default="gemini")
    parser.add_argument("--case", choices=[*CASES, "matrix"], default="smoke")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--free-confirmed", action="store_true")
    parser.add_argument("--billing-unlinked", action="store_true")
    parser.add_argument("--smoke-report", type=Path)
    for unit in ("rpm", "tpm", "rpd", "tpd"):
        parser.add_argument(f"--remaining-{unit}", type=int)
    args = parser.parse_args()
    if args.check:
        print(
            json.dumps(
                {
                    "provider_keys_present": {
                        name: bool(os.getenv(key, "").strip())
                        for name, key in KEY_VARIABLES.items()
                    },
                    "actual_http_calls": 0,
                }
            )
        )
        return 0
    access = quota = None
    if args.live:
        try:
            if all(
                value is not None
                for value in (args.remaining_rpm, args.remaining_tpm, args.remaining_rpd)
            ):
                quota = LiveQuota(
                    rpm=args.remaining_rpm,
                    tpm=args.remaining_tpm,
                    rpd=args.remaining_rpd,
                    tpd=args.remaining_tpd,
                )
            access = authorize_live(args, quota)
        except (IntegrationStopError, ValidationError) as exc:
            reason = str(exc) if isinstance(exc, IntegrationStopError) else "invalid_quota_headroom"
            print(json.dumps({"mode": "blocked", "reason": reason, "actual_http_calls": 0}))
            return 2
    os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
    logging.disable(logging.CRITICAL)
    try:
        report = asyncio.run(execute(args.provider, args.case, access=access))
    except Exception:
        if not args.live:
            raise
        print(
            json.dumps(
                {"mode": "live", "reason": "unexpected_live_run_failure", "actual_http_calls": None}
            )
        )
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(
        args.live
        and (
            any(run["failure"] or run["matched_expectation"] is False for run in report["runs"])
            or (args.case == "smoke" and not report["smoke_passed"])
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
