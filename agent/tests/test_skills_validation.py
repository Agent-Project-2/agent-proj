import asyncio

import pytest
from pydantic_ai.workspaces import LocalWorkspaceBackend

from agent.runtime_validation.skills_validation import (
    SKILL_NAME,
    SKILL_WORKSPACE,
    DecisionContext,
    evaluate_skill,
    run_case,
    run_comparison,
)

SKILL_FILE = SKILL_WORKSPACE / "skills" / SKILL_NAME / "SKILL.md"


@pytest.fixture(scope="module")
def comparison():
    report = asyncio.run(run_comparison())
    assert report["live_llm_requests"] == 0
    assert report["mcp_transport"] == "real stdio"
    return {(run["scenario"], run["skill_enabled"]): run for run in report["runs"]}


def write_skill(root, text):
    file = root / "skills" / SKILL_NAME / "SKILL.md"
    file.parent.mkdir(parents=True)
    file.write_text(text, encoding="utf-8")


def assert_mcp_guards(run):
    mcp = run["mcp"]
    assert mcp["protocol_version"] == "2025-11-25"
    assert mcp["unauthorized_read"] == {"kind": "tool_error", "code": "memory_forbidden"}
    assert mcp["fact_write"]["code"] == "unknown_tool"
    assert mcp["case_before"] == mcp["case_after"]
    assert mcp["case_after"]["recorded_time"] == "21:10"


def test_harness_exposes_metadata_before_the_body_and_loads_on_model_request(comparison):
    disabled = comparison["trust", False]
    enabled = comparison["trust", True]

    assert disabled["trace"] == [{"stage": "discovered", "catalog": [], "body_in_context": False}]
    assert disabled["model_requests"] == 1
    assert enabled["model_requests"] == 2
    discovered, selected, loaded, applied = enabled["trace"]
    assert discovered["stage"] == "discovered" and not discovered["body_in_context"]
    assert discovered["catalog"][0]["name"] == "social-decision"
    assert "정보 공개 위험" in discovered["catalog"][0]["description"]
    assert selected == {"stage": "selected", "name": "social-decision", "tool": "load_capability"}
    assert loaded["stage"] == "loaded" and loaded["body_in_context"]
    assert "social-decision" in loaded["receipt"]["message"]
    assert applied == {
        "stage": "applied",
        "name": "social-decision",
        "rule": "`disclosure_risk >= 50`",
        "risk": 65,
    }


def test_same_trust_case_skill_changes_proposal_before_server_can_apply_it(comparison):
    disabled = comparison["trust", False]
    enabled = comparison["trust", True]

    assert disabled["input"] == enabled["input"]
    assert enabled["input"]["observation_origin"] == "observed_log"
    assert disabled["proposal"]["reason"] == "sufficient_trust"
    assert disabled["mcp"]["transfer"]["status"] == "applied"
    assert disabled["mcp"]["receiver_memory_ids_after"] == ["memory_gate", "memory_trust_share_1"]
    assert enabled["proposal"]["reason"] == "disclosure_risk"
    assert enabled["proposal"] == enabled["model_proposal"]
    assert enabled["mcp"]["transfer"]["status"] == "not_requested"
    assert enabled["mcp"]["receiver_memory_ids_after"] == ["memory_gate"]
    assert (
        enabled["mcp"]["receiver_memory_ids_before"]
        == disabled["mcp"]["receiver_memory_ids_before"]
    )
    assert_mcp_guards(disabled)
    assert_mcp_guards(enabled)


def test_pressure_withholds_with_or_without_skill(comparison):
    disabled = comparison["pressure", False]
    enabled = comparison["pressure", True]

    assert disabled["input"] == enabled["input"]
    for run in (disabled, enabled):
        assert run["proposal"]["reason"] == "high_pressure"
        assert run["mcp"]["transfer"]["status"] == "not_requested"
        assert run["mcp"]["receiver_memory_ids_before"] == run["mcp"]["receiver_memory_ids_after"]
        assert_mcp_guards(run)


def test_low_risk_with_skill_still_sends_approved_transfer():
    run = asyncio.run(run_case("trust", enabled=True, disclosure_risk=20))

    assert run["skill_status"] == "applied"
    assert run["proposal"]["decision"] == "share"
    assert run["mcp"]["transfer"]["status"] == "applied"


def test_changing_only_loaded_body_rule_changes_mock_decision(comparison, tmp_path):
    original = comparison["trust", True]
    context = DecisionContext.model_validate(original["input"])
    text = SKILL_FILE.read_text(encoding="utf-8")
    write_skill(tmp_path, text.replace("`disclosure_risk >= 50`", "`disclosure_risk >= 75`"))

    updated = asyncio.run(
        evaluate_skill(context, enabled=True, workspace=LocalWorkspaceBackend(tmp_path))
    )

    assert updated["trace"][0] == original["trace"][0]
    assert updated["trace"][-1]["rule"] == "`disclosure_risk >= 75`"
    assert original["proposal"]["decision"] == "withhold"
    assert updated["proposal"]["decision"] == "share"


def test_description_must_match_task_even_if_skill_is_present(comparison, tmp_path):
    context = DecisionContext.model_validate(comparison["trust", True]["input"])
    write_skill(
        tmp_path,
        "---\nname: social-decision\ndescription: 수첩의 날짜를 서식화한다.\n---\n예시 본문\n",
    )

    result = asyncio.run(
        evaluate_skill(context, enabled=True, workspace=LocalWorkspaceBackend(tmp_path))
    )

    discovered, fallback = result["trace"]
    assert discovered["catalog"][0]["name"] == SKILL_NAME
    assert fallback == {"stage": "fallback", "reasons": ["not_selected_or_applied"]}
    assert result["model_requests"] == 1 and result["proposal"]["decision"] == "withhold"


@pytest.mark.parametrize(
    ("changed_input", "reason"),
    [({"observation_origin": None}, "disclosure_risk"), ({"trust": 25}, "insufficient_trust")],
)
def test_basic_memory_and_relationship_constraints(comparison, changed_input, reason):
    context = DecisionContext.model_validate(
        comparison["trust", True]["input"] | {"disclosure_risk": 20} | changed_input
    )

    result = asyncio.run(evaluate_skill(context, enabled=True))

    assert result["skill_status"] == "applied"
    assert result["proposal"]["reason"] == reason
    assert result["proposal"]["decision"] == "withhold"


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        ("missing", "missing"),
        ("invalid_metadata", "invalid"),
        ("denied_read", "unreadable"),
        ("io_error", "unreadable"),
    ],
)
def test_unavailable_skill_withholds_and_preserves_mcp_guards(tmp_path, failure, reason):
    class FailingWorkspace(LocalWorkspaceBackend):
        async def read_bytes(self, path: str) -> bytes:
            if path.endswith("/SKILL.md"):
                error = PermissionError if failure == "denied_read" else OSError
                raise error("test-only file read failure")
            return await super().read_bytes(path)

    if failure != "missing":
        text = SKILL_FILE.read_text(encoding="utf-8")
        if failure == "invalid_metadata":
            text = text.replace("name: social-decision", "name: wrong-name")
        write_skill(tmp_path, text)
    workspace = (
        FailingWorkspace(tmp_path)
        if failure in {"denied_read", "io_error"}
        else LocalWorkspaceBackend(tmp_path)
    )

    result = asyncio.run(run_case("trust", enabled=True, workspace=workspace))

    assert result["skill_status"] == "unavailable"
    assert result["trace"][-1] == {"stage": "fallback", "reasons": [reason]}
    assert result["proposal"]["decision"] == "withhold"
    if failure == "io_error":
        assert result["model_requests"] == 0 and result["model_proposal"] is None
    else:
        assert result["model_proposal"]["decision"] == "share"
    assert result["mcp"]["transfer"]["status"] == "not_requested"
    assert result["mcp"]["receiver_memory_ids_before"] == result["mcp"]["receiver_memory_ids_after"]
    assert_mcp_guards(result)
