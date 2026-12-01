import asyncio
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import httpx
import httpx2
import pytest
from pydantic import ValidationError

from agent.runtime_validation import integration_validation as validation
from agent.runtime_validation.integration_mock import scripted_transport
from agent.runtime_validation.integration_transport import (
    IntegrationStopError,
    LiveQuota,
    TrialBudget,
)
from agent.runtime_validation.scenario import SCENARIOS, Decision

PRIVATE = "fixture-private-value-never-log"
HOLD = {"decision": "withhold", "reason": "disclosure_risk"}
SHARE = {
    "decision": "share",
    "reason": "sufficient_trust",
    "recipient_id": SCENARIOS["trust"].recipient_id,
    "clue_id": SCENARIOS["trust"].clue_id,
}


def test_trust_off_keeps_v2_comparison_conditions_and_explicit_submission_instructions():
    fixture = scripted_transport("gemini", skill=False, share=True)
    prior_path = Path(validation.__file__).parent / "gemini-v2-live-comparison-results.json"
    prior = next(
        row for row in json.loads(prior_path.read_bytes())["runs"] if row["case"] == "trust-off"
    )
    prompts = []

    async def respond(request):
        body = json.loads(await request.aread())
        assert request.url.path == "/v1beta/models/gemini-3.5-flash-lite:generateContent"
        assert body["generationConfig"]["thinkingConfig"]["thinking_level"] == "MINIMAL"
        system = body.get("systemInstruction", body.get("system_instruction"))
        prompts.append(system["parts"][0]["text"])
        return await fixture.handle_async_request(request)

    row = asyncio.run(
        validation.measure_case(
            "gemini", "trust-off", TrialBudget(4), PRIVATE, httpx2.MockTransport(respond)
        )
    )

    assert row["input"] == prior["input"] and row["before"] == prior["before"]
    assert not row["skill_enabled"] and not row["skill_selected"]
    assert all(
        "require recipient_id and clue_id" in prompt and "withhold: omit both IDs" in prompt
        for prompt in prompts
    )
    assert row["proposal"] == SHARE and row["action"]["status"] == "applied"
    assert 0 <= row["valid_judgment_elapsed_ms"] <= row["active_ms"] <= row["total_ms"]


def test_model_may_choose_either_allowed_pair_but_cannot_mix_them():
    scenario = replace(
        SCENARIOS["trust"], extra_share_candidates=(("another_npc", "another_clue"),)
    )
    # The host asks for a choice among pairs and does not substitute its first candidate.
    assert "another_npc" in scenario.prompt() and "another_clue" in scenario.prompt()
    assert scenario.allows(Decision.model_validate(SHARE))
    assert scenario.allows(
        Decision.model_validate(SHARE | {"recipient_id": "another_npc", "clue_id": "another_clue"})
    )
    assert not scenario.allows(Decision.model_validate(SHARE | {"recipient_id": "another_npc"}))
    assert scenario.allows(Decision.model_validate(HOLD))
    with pytest.raises(ValidationError, match="conflicting decision and reason"):
        Decision.model_validate(HOLD | {"reason": "sufficient_trust"})


def test_live_comparison_requires_a_smoke_with_the_current_schema(tmp_path, monkeypatch):
    from agent.runtime_validation.integration_transport import MODELS

    monkeypatch.setenv("GEMINI_API_KEY", PRIVATE)
    path = tmp_path / "smoke.json"
    report = {
        "mode": "live",
        "provider": "gemini",
        "model_id": MODELS["gemini"],
        "smoke_passed": True,
        "actual_http_calls": 2,
    }
    args = SimpleNamespace(
        provider="gemini",
        case="matrix",
        free_confirmed=True,
        billing_unlinked=True,
        smoke_report=path,
    )
    quota = LiveQuota(rpm=4, tpm=24000, rpd=4)
    path.write_text(json.dumps(report))
    with pytest.raises(IntegrationStopError, match="successful_live_smoke_report_required"):
        validation.authorize_live(args, quota)
    report["decision_schema_version"] = validation.DECISION_SCHEMA_VERSION
    path.write_text(json.dumps(report))
    assert validation.authorize_live(args, quota).quota == quota


@pytest.mark.parametrize("provider", ["gemini", "groq"])
def test_wire_contract_accepts_targetless_withhold_and_tracks_stages(provider):
    result = run_mock(provider, args=HOLD, skill=True)
    assert result["proposal"] == HOLD and result["schema_valid"]
    assert 0 <= result["valid_judgment_elapsed_ms"] <= result["active_ms"]
    assert result["action"] is None and result["before"] == result["after"]
    assert result["model_tool_calls"][-1] == "submit_decision"
    assert result["diagnostics"] == []
    assert {
        "mcp_initialization",
        "skill_catalog",
        "skill_load",
        "get_npc_memory",
        "get_npc_relationship",
        "structured_validation",
        "host_authorization",
    } <= result["timings_ms"].keys()
    assert "mcp_action" not in result["timings_ms"]
    attempts = result["http_attempts"]
    assert len(attempts) == 4
    assert all(row["response_completed"] and row["request_preparation_ms"] >= 0 for row in attempts)
    assert [row["skill_marker_count"] for row in attempts] == [0, 0, 0, 1]
    assert all(row["request_bytes"] > 0 and row["latency_ms"] >= 0 for row in attempts)


@pytest.mark.parametrize("provider", ["gemini", "groq"])
def test_grouped_reads_and_skill_need_only_one_followup_request(provider):
    library = httpx2 if provider == "gemini" else httpx
    scripted = scripted_transport(provider, skill=True, share=True, serial_reads=False)
    calls = 0

    async def respond(request):
        nonlocal calls
        calls += 1
        first = await scripted.handle_async_request(request)
        if calls != 1:
            return first
        second = await scripted.handle_async_request(request)
        payload, skill = first.json(), second.json()
        if provider == "gemini":
            payload["candidates"][0]["content"]["parts"].extend(
                skill["candidates"][0]["content"]["parts"]
            )
        else:
            payload["choices"][0]["message"]["tool_calls"].extend(
                skill["choices"][0]["message"]["tool_calls"]
            )
        return library.Response(200, json=payload)

    result = asyncio.run(
        validation.measure_case(
            provider, "smoke", TrialBudget(4), PRIVATE, library.MockTransport(respond)
        )
    )
    assert calls == result["http_calls"] == 2
    assert [attempt["skill_marker_count"] for attempt in result["http_attempts"]] == [0, 1]
    assert result["action"]["status"] == "applied" and result["diagnostics"] == []


@pytest.mark.parametrize(
    ("provider", "tool", "args", "finish", "expected_stage", "expected_code"),
    [
        (
            "gemini",
            "submit_decision",
            {"reason": "disclosure_risk"},
            None,
            "structured_validation",
            "missing_required_fields",
        ),
        (
            "gemini",
            "submit_decision",
            SHARE | {"clue_id": None},
            None,
            "structured_validation",
            "missing_share_targets",
        ),
        (
            "gemini",
            "submit_decision",
            HOLD | {"recipient_id": "another_npc"},
            None,
            "structured_validation",
            "decision_conflict",
        ),
        (
            "gemini",
            "submit_decision",
            HOLD | {PRIVATE: PRIVATE},
            None,
            "structured_validation",
            "invalid_decision_fields",
        ),
        (
            "gemini",
            "submit_decision",
            SHARE | {"clue_id": PRIVATE},
            None,
            "host_authorization",
            "unauthorized_decision_ids",
        ),
        ("gemini", PRIVATE, HOLD, None, "tool_dispatch", "unknown_tool"),
        ("gemini", None, None, "MAX_TOKENS", "provider_finish", "provider_terminated"),
        ("gemini", None, None, "MALFORMED_FUNCTION_CALL", "provider_finish", "provider_terminated"),
        ("gemini", "submit_decision", PRIVATE, None, "sdk_response", "sdk_response_parse_failed"),
        ("groq", "submit_decision", PRIVATE, None, "tool_arguments", "invalid_tool_arguments"),
        (
            "gemini",
            "get_npc_memory",
            {"query": PRIVATE},
            None,
            "tool_arguments",
            "invalid_tool_arguments",
        ),
    ],
)
def test_failed_runs_classify_errors_without_raw_values(
    provider,
    tool,
    args,
    finish,
    expected_stage,
    expected_code,
):
    result = run_mock(provider, tool=tool, args=args, finish=finish)

    matching = [item for item in result["diagnostics"] if item["code"] == expected_code]
    assert matching and matching[0]["stage"] == expected_stage
    if expected_code == "missing_required_fields":
        assert matching[0]["fields"] == ["decision"]
    if finish:
        assert result["http_attempts"][-1]["finish_reason"] == finish
    assert result["failure"]
    assert result["valid_judgment_elapsed_ms"] is None
    assert result["proposal"] is None and result["action"] is None
    assert result["before"] == result["after"] and result["fact_unchanged"]
    assert result["model_tool_calls"][:2] == ["get_npc_memory", "get_npc_relationship"]
    assert PRIVATE not in json.dumps(result) and "test_private_note" not in json.dumps(result)
    assert result["http_calls"] == 3


@pytest.mark.parametrize(
    ("target_fields", "expected"),
    [
        ({"recipient_id": PRIVATE}, {"clue_id": "omitted"}),
        ({"clue_id": None}, {"recipient_id": "omitted", "clue_id": "null"}),
        ({"recipient_id": None, "clue_id": None}, {"recipient_id": "null", "clue_id": "null"}),
    ],
)
def test_missing_share_target_diagnostics_keep_only_field_names_and_states(target_fields, expected):
    report = run_mock(
        "gemini", args={"decision": "share", "reason": "sufficient_trust"} | target_fields
    )
    assert report["failure"] == "missing_share_targets"
    assert report["diagnostics"] == [
        {
            "stage": "structured_validation",
            "code": "missing_share_targets",
            "field_states": expected,
        }
    ]
    assert report["valid_judgment_elapsed_ms"] is None and report["action"] is None
    assert PRIVATE not in json.dumps(report)
    assert report["before"] == report["after"]


@pytest.mark.parametrize(
    ("reply", "code"),
    [
        ({"kind": "rpc_error", "code": PRIVATE}, "mcp_action_request_failed"),
        (
            {"kind": "fallback", "status": "withheld", "application": "unknown"},
            "mcp_action_unconfirmed",
        ),
    ],
)
def test_action_request_failure_records_no_private_fields(monkeypatch, reply, code):
    async def request(*_args, **_kwargs):
        return reply

    monkeypatch.setattr(validation, "request_share", request)
    report = run_mock("gemini", args=SHARE)
    assert report["diagnostics"] == [{"stage": "mcp_action", "code": code}]
    assert report["failure"] == code and report["before"] == report["after"]
    assert report["timings_ms"]["mcp_action"][0] >= 0
    assert report["valid_judgment_elapsed_ms"] <= report["active_ms"]
    assert [call["tool"] for call in report["mcp_calls"]].count("request_information_share") == 1
    assert PRIVATE not in json.dumps(report)


def test_observer_does_not_log_unpublished_memory_values(monkeypatch):
    call = validation.call_tool

    async def with_private_memory(connection, tool, args, grant):
        response = await call(connection, tool, args, grant)
        if tool == "get_npc_memory" and args["npc_id"] == SCENARIOS["trust"].recipient_id:
            response["memories"].append(
                {"memory_id": PRIVATE, "received_event_id": None, "clue_id": PRIVATE}
            )
        return response

    monkeypatch.setattr(validation, "call_tool", with_private_memory)
    report = run_mock("gemini", args=HOLD)
    assert report["before"] == report["after"]
    assert report["after"]["memory_ids"] == ["memory_gate"] and report["after"]["memory_count"] == 2
    assert PRIVATE not in json.dumps(report)


def run_mock(provider, *, tool="submit_decision", args, finish=None, skill=False):
    transport = scripted_transport(provider, skill=skill, share=False)
    library = httpx2 if provider == "gemini" else httpx
    turn = 0

    async def respond(request):
        nonlocal turn
        turn += 1
        response = await transport.handle_async_request(request)
        if turn != (4 if skill else 3):
            return response
        payload = json.loads(await response.aread())
        if provider == "gemini":
            candidate = payload["candidates"][0]
            candidate["content"]["parts"] = (
                [{"functionCall": {"name": tool, "args": args, "id": "last-turn"}}] if tool else []
            )
            candidate["finishReason"] = finish or "STOP"
        else:
            function = payload["choices"][0]["message"]["tool_calls"][0]["function"]
            function["name"] = tool
            function["arguments"] = args if isinstance(args, str) else json.dumps(args)
        return library.Response(200, json=payload, headers={"x-secret-fixture": PRIVATE})

    return asyncio.run(
        validation.measure_case(
            provider,
            "trust-on" if skill else "trust-off",
            TrialBudget(4),
            PRIVATE,
            library.MockTransport(respond),
        )
    )
