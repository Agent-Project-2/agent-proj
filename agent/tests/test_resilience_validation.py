import asyncio
import json

import pytest

from agent.runtime_validation.llm import CallBudget, Error, LlmRequestError, TokenUsage
from agent.runtime_validation.resilience_validation import run_matrix


@pytest.fixture(scope="module")
def runs():
    report = asyncio.run(run_matrix())
    assert report["live_provider_requests"] == 0
    return report["runs"]


@pytest.mark.parametrize(
    ("name", "cause", "sdk_attempts"),
    [
        ("sdk_missing_key", "missing_api_key", 0),
        ("sdk_auth", "authentication_error", 1),
        ("sdk_429", "rate_limited", 1),
        ("sdk_network", "api_error", 1),
        ("sdk_timeout", "timeout", 1),
        ("sdk_503", "api_error", 1),
        ("sdk_bad_json", "invalid_structured_output", 1),
        ("alternative_without_free_confirmation", "free_tier_unconfirmed", 0),
        ("alternative_over_token_budget", "token_budget_exceeded", 0),
    ],
)
def test_provider_failure_after_actual_skill_load_does_not_dispatch_or_switch(
    runs, name, cause, sdk_attempts
):
    result = runs[name]

    assert result["failure"] == {"stage": "provider", "cause": cause}
    assert "applied" in result["skill_stages"]
    assert result["mock_http_attempts"] == sdk_attempts
    assert result["skill_in_mock_http_request"] == bool(sdk_attempts)
    assert result["reserved_model_attempts"] == 1 + sdk_attempts
    assert result["action"] == {"attempts": 0, "request_sent": False, "application": "not_applied"}


def test_explicit_provider_choice_reuses_identical_integration_and_budget(runs):
    for name in ("gemini", "groq"):
        result = runs[f"{name}_explicit"]
        assert result["provider"] == name and result["failure"] is None
        assert result["mock_http_attempts"] == 1 and result["reserved_model_attempts"] == 2
        assert result["skill_in_mock_http_request"] and result["action"]["application"] == "applied"
        assert result["observer"]["received_event_ids"] == ["trust_share_1"]


@pytest.mark.parametrize(
    ("name", "stage", "cause"),
    [
        ("bad_structure", "model", "invalid_structured_output"),
        ("wrong_npc", "model", "unauthorized_decision_ids"),
        ("wrong_clue", "model", "unauthorized_decision_ids"),
        ("wrong_action", "model", "invalid_structured_output"),
        ("unknown_tool", "tools", "unknown_tool"),
        ("mcp_invalid_arguments", "mcp_action", "invalid_arguments"),
        ("skill_missing", "skill", "skill_missing"),
        ("skill_metadata", "skill", "skill_invalid"),
        ("skill_read", "skill", "skill_unreadable"),
    ],
)
def test_invalid_input_or_skill_is_stopped_at_the_appropriate_boundary(runs, name, stage, cause):
    result = runs[name]
    assert result["failure"] == {"stage": stage, "cause": cause}
    assert result["action"]["request_sent"] == (name == "mcp_invalid_arguments")
    assert result["action"]["application"] == "not_applied"


@pytest.mark.parametrize(
    ("name", "cause", "model_attempts", "skill_loads"),
    [
        ("model_over_request_budget", "request_budget_exceeded", 1, 1),
        ("tool_loop_over_request_budget", "request_budget_exceeded", 3, 3),
        ("tool_loop_over_tool_budget", "tool_budget_exceeded", 3, 2),
        ("action_over_tool_budget", "tool_budget_exceeded", 2, 1),
        ("execution_timeout", "execution_timeout", 2, 1),
    ],
)
def test_full_run_limits_count_skill_steps_repeated_tools_and_action(
    runs, name, cause, model_attempts, skill_loads
):
    result = runs[name]
    assert result["failure"]["cause"] == cause
    assert result["reserved_model_attempts"] == model_attempts
    assert result["tool_attempts"].count("load_capability") == skill_loads
    assert len(result["tool_attempts"]) <= result["limits"]["tools"]
    assert result["action"]["attempts"] == 0


def test_real_connection_start_and_exit_stop_before_action(runs):
    start = runs["mcp_start"]
    stopped = runs["mcp_exit"]
    assert start["failure"] == {"stage": "mcp_connect", "cause": "mcp_unavailable"}
    assert start["reserved_model_attempts"] == 0 and start["observer"]["memories_before"] is None
    assert stopped["failure"] == {"stage": "mcp_action", "cause": "mcp_unavailable"}
    assert "applied" in stopped["skill_stages"] and stopped["observer"]["memories_after"] is None
    for result in (start, stopped):
        assert result["action"] == {
            "attempts": 0,
            "request_sent": False,
            "application": "not_applied",
        }


def test_real_server_commits_before_injected_response_loss_and_runtime_never_retries(runs):
    result = runs["mcp_ack_lost"]

    assert result["failure"] == {"stage": "mcp_action", "cause": "mcp_unavailable"}
    assert result["action"] == {"attempts": 1, "request_sent": True, "application": "unknown"}
    assert result["dropped_real_mcp_acks"] == 1
    assert result["tool_attempts"].count("request_information_share") == 1
    assert result["observer"]["received_event_ids"] == ["trust_share_1"]
    assert result["observer"]["memories_before"] == 1 and result["observer"]["memories_after"] == 2
    assert result["observer"]["case_unchanged"] is True


def test_all_failure_results_are_safe_and_known_unchanged_states_are_observed(runs):
    for name, result in runs.items():
        if result["failure"] is None:
            continue
        assert result["decision"] == {
            "decision": "withhold",
            "recipient_id": None,
            "clue_id": None,
            "reason": "disclosure_risk",
        }
        assert "공개된 조사 기록" in result["fallback_message"]
        assert "test_private_note" not in json.dumps(result)
        assert "fixture-key" not in json.dumps(result)
        if name not in {"mcp_start", "mcp_exit", "mcp_ack_lost"}:
            assert result["observer"]["memories_unchanged"] is True
            assert result["observer"]["case_unchanged"] is True


def test_known_token_overrun_is_not_hidden_by_an_unmeasured_previous_turn():
    budget = CallBudget(max_requests=2, max_total_tokens=500, max_output_tokens=100)
    budget.reserve(0)
    budget.reserve(0)
    budget.record_usage(TokenUsage(input_tokens=501))

    assert budget.usage.total_tokens is None
    with pytest.raises(LlmRequestError, match=Error.TOKEN_BUDGET):
        budget.check_reported_usage()
