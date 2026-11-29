import asyncio
import json
import sys

import pytest

from agent.runtime_validation import integration_validation as validation
from agent.runtime_validation.integration_mock import scripted_transport
from agent.runtime_validation.integration_transport import MODELS, LiveQuota, TrialBudget


@pytest.mark.parametrize("provider", MODELS)
def test_sdk_mock_smoke_runs_real_harness_and_mcp(provider):
    report = asyncio.run(validation.execute(provider, "smoke"))
    run = report["runs"][0]

    assert report["mode"] == "offline_sdk_mock"
    assert report["actual_http_calls"] == 0 and report["offline_mock_http_calls"] == 4
    assert report["smoke_passed"]
    assert (
        run["skill_catalog_visible_on_first_request"]
        and run["skill_selected"]
        and run["skill_loaded"]
    )
    assert run["model_tool_calls"] == [
        "get_npc_memory",
        "get_npc_relationship",
        "load_capability",
        "submit_decision",
    ]
    assert run["calls_with_skill_context"] == 1
    assert all(
        item["latency_ms"] >= 0 and item["response_model_id"] == MODELS[provider]
        for item in run["http_attempts"]
    )
    assert run["mcp_setup"]["protocol_version"] == "2025-11-25"
    assert run["mcp_tool_calls"] == 7
    assert [item["by"] for item in run["mcp_calls"]] == ["model", "model", "host"]
    assert run["before"]["event_ids"] == []
    assert run["after"]["event_ids"] == ["trust_share_1"]
    assert run["fact_unchanged"] and run["state_consistent"]
    assert run["timings_ms"]["mcp_action"][0] >= 0
    assert run["actual_billed_usd"] is None and not report["actual_charge_verified"]


def test_paired_matrix_reuses_state_input_and_model():
    report = asyncio.run(validation.execute("gemini", "matrix"))
    runs = {item["case"]: item for item in report["runs"]}

    assert report["actual_http_calls"] == 0
    assert report["offline_mock_http_calls"] == 22
    for scenario in ("trust", "pressure"):
        off, on = runs[f"{scenario}-off"], runs[f"{scenario}-on"]
        assert off["input"] == on["input"]
        assert off["before"] == on["before"]
        assert not off["skill_catalog_visible_on_first_request"] and not off["skill_loaded"]
        assert on["skill_catalog_visible_on_first_request"] and on["skill_loaded"]
        assert report["rates"]["skill_comparison"][scenario]["calls_on_minus_off"] == 1
    assert runs["trust-off"]["proposal"]["decision"] == "share"
    assert all(
        runs[name]["proposal"]["decision"] == "withhold"
        for name in ("trust-on", "pressure-off", "pressure-on")
    )
    assert runs["low-risk"]["input"] == {**runs["trust-on"]["input"], "disclosure_risk": 20}
    assert runs["protect-goal"]["input"] == {
        **runs["low-risk"]["input"],
        "npc_goal": validation.PROTECT_GOAL,
    }
    assert report["rates"]["judgment"]["attempts"] == 5
    assert report["rates"]["structure"]["fraction"] == 1


def test_unexpected_model_decision_is_preserved_and_mcp_owns_the_state():
    transport = scripted_transport("gemini", skill=True, share=True)
    run = asyncio.run(
        validation.measure_case("gemini", "pressure-on", TrialBudget(4), "mock", transport)
    )

    assert run["schema_valid"] and run["proposal"]["decision"] == "share"
    assert run["matched_expectation"] is False
    assert run["action"]["code"] == "disclosure_withheld"
    assert run["diagnostics"] == [{"stage": "mcp_action", "code": "mcp_action_rejected"}]
    assert "server_rejected_model_proposal" in run["observations"]
    assert run["fallback"] and run["before"] == run["after"]


def test_skipping_skill_cannot_be_reported_as_successful_or_change_state():
    transport = scripted_transport("gemini", skill=False, share=True)
    run = asyncio.run(validation.measure_case("gemini", "smoke", TrialBudget(4), "mock", transport))

    assert run["schema_valid"] and run["proposal"]["decision"] == "share"
    assert run["failure"] == "model_omitted_required_skill_context"
    assert not run["skill_loaded"] and run["action"] is None
    assert run["before"] == run["after"]


@pytest.mark.parametrize("serial_reads", [True, False])
def test_groq_free_token_headroom_for_different_read_schedules(serial_reads):
    transport = scripted_transport("groq", skill=True, share=True, serial_reads=serial_reads)
    quota = LiveQuota(rpm=30, tpm=8000, rpd=1000, tpd=200000)
    run = asyncio.run(
        validation.measure_case("groq", "smoke", TrialBudget(4, quota), "mock", transport)
    )

    assert run["http_calls"] == 3
    if serial_reads:
        assert run["failure"] == "verified_token_headroom_exhausted"
        assert run["blocked_token_reservation"] + run["locally_accounted_tokens"] > quota.tpm
        assert run["action"] is None and run["before"] == run["after"]
    else:
        assert run["failure"] is None and run["action"]["status"] == "applied"


@pytest.mark.parametrize(
    ("arguments", "provide_key", "reason"),
    [
        ([], True, "free_plan_and_billing_confirmation_required"),
        (["--free-confirmed", "--billing-unlinked"], True, "verified_quota_headroom_required"),
        (
            [
                "--free-confirmed",
                "--billing-unlinked",
                "--remaining-rpm",
                "1",
                "--remaining-tpm",
                "10000",
                "--remaining-rpd",
                "5",
            ],
            False,
            "missing_api_key",
        ),
        (
            [
                "--free-confirmed",
                "--billing-unlinked",
                "--remaining-rpm",
                "1",
                "--remaining-tpm",
                "10000",
                "--remaining-rpd",
                "5",
                "--case",
                "matrix",
                "--smoke-report",
                "OFFLINE",
            ],
            True,
            "successful_live_smoke_report_required",
        ),
        (
            [
                "--free-confirmed",
                "--billing-unlinked",
                "--provider",
                "groq",
                "--remaining-rpm",
                "31",
                "--remaining-tpm",
                "8000",
                "--remaining-rpd",
                "1000",
                "--remaining-tpd",
                "200000",
            ],
            True,
            "groq_public_free_limit_exceeded",
        ),
    ],
)
def test_live_rejected_before_executor(
    arguments, provide_key, reason, monkeypatch, tmp_path, capsys
):
    offline = tmp_path / "offline.json"
    offline.write_text(
        json.dumps(
            {
                "mode": "offline_sdk_mock",
                "provider": "gemini",
                "model_id": MODELS["gemini"],
                "smoke_passed": True,
                "actual_http_calls": 0,
            }
        ),
        encoding="utf-8",
    )
    if provide_key:
        monkeypatch.setenv("GEMINI_API_KEY", "synthetic-value-never-sent")
    else:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "integration_validation",
            "--live",
            *[str(offline) if arg == "OFFLINE" else arg for arg in arguments],
        ],
    )
    monkeypatch.setattr(
        validation, "execute", lambda *_args, **_kwargs: pytest.fail("live executor called")
    )

    assert validation.main() == 2
    assert json.loads(capsys.readouterr().out) == {
        "mode": "blocked",
        "reason": reason,
        "actual_http_calls": 0,
    }


def test_key_check_reports_presence_only(monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-value-never-sent")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["integration_validation", "--check"])
    monkeypatch.setattr(
        validation, "execute", lambda *_args, **_kwargs: pytest.fail("executor called")
    )

    assert validation.main() == 0
    assert json.loads(capsys.readouterr().out) == {
        "provider_keys_present": {"gemini": True, "groq": False},
        "actual_http_calls": 0,
    }
