import pytest
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

INVESTIGATOR = Principal.investigator()
HARIN = Principal.npc("haewon")


@pytest.fixture
def session(case):
    return GameSession.new(case, "s-1")


@pytest.fixture
def call(session, contract):
    """도구를 호출하고 호출·결과가 공통 계약 형식인지 함께 확인한다."""

    def run(principal, name, responder=None, **arguments):
        payload = {"name": name, "arguments": {"sessionId": session.session_id, **arguments}}
        contract(payload, "Call", schema="mcp")
        result = call_game_tool(session, principal, payload, responder)
        contract(result, "VersionedResult", schema="mcp")
        assert result["contractVersion"] == 1
        return result

    return run


def outcome(result):
    return result["outcome"]


def test_investigator_world_state_shows_current_place_and_observable_residents(call, session):
    value = outcome(call(INVESTIGATOR, "get_world_state"))["value"]
    expected_residents = [
        npc_id
        for npc_id, placement in session.resident_placements().items()
        if placement["locationId"] == "square"
    ]
    assert value == {
        "caseId": "case-01",
        "locationId": "square",
        "locationName": session.case.place("square")["name"],
        "gameMinute": 840,
        "residentIds": expected_residents,
        "stateVersion": 1,
    }


def test_npc_world_state_uses_own_schedule_only(call, session):
    haewon_place = session.resident_placements()["haewon"]["locationId"]
    value = outcome(call(HARIN, "get_world_state"))["value"]
    assert value["locationId"] == haewon_place
    assert value["residentIds"] == ["haewon"]
    assert value["locationId"] != session.location_id


def test_investigator_evidence_omits_acquisition_route(call):
    value = outcome(call(INVESTIGATOR, "get_accessible_evidence"))["value"]
    assert [item["id"] for item in value["evidence"]] == ["E01"]
    assert "acquired" not in value["evidence"][0]

    single = outcome(call(INVESTIGATOR, "get_accessible_evidence", evidenceId="E01"))
    assert single["value"] == value


@pytest.mark.parametrize("evidence_id", ["E04", "missing"])
def test_unacquired_and_unknown_evidence_share_one_error(call, evidence_id):
    error = outcome(call(INVESTIGATOR, "get_accessible_evidence", evidenceId=evidence_id))
    assert error["kind"] == "error"
    assert error["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_npc_does_not_see_investigator_only_evidence(call):
    # 해원은 자기 자료(E08·E15)만 본다. 범위 전체는 test_npc_evidence(서버·계약 차이 2-4).
    value = outcome(call(HARIN, "get_accessible_evidence"))["value"]
    assert [item["id"] for item in value["evidence"]] == ["E08", "E15"]
    error = outcome(call(HARIN, "get_accessible_evidence", evidenceId="E01"))
    assert error["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_present_evidence_rule_rejection_is_action_result(call, session):
    result = call(
        INVESTIGATOR, "present_evidence", requestId="m-1", npcId="taeseok", evidenceId="E04"
    )
    assert outcome(result)["kind"] == "ok"
    assert outcome(result)["value"] == {
        "requestId": "m-1",
        "status": "rejected",
        "error": {
            "code": "EVIDENCE_NOT_ACQUIRED",
            "message": "이 수사에서 확보한 증거만 제시할 수 있습니다.",
        },
    }
    assert session.state_version == 1


def test_present_evidence_accepts_once_and_replays_like_http(call, session):
    replies = []

    def responder(context):
        replies.append(context)
        return "자백서에 적은 그대로입니다."

    args = {"requestId": "m-1", "npcId": "taeseok", "evidenceId": "E01"}
    first = outcome(call(INVESTIGATOR, "present_evidence", responder, **args))["value"]
    again = outcome(call(INVESTIGATOR, "present_evidence", responder, **args))["value"]

    assert first["status"] == "accepted" and "replayed" not in first
    assert again == {**first, "replayed": True}
    assert len(replies) == 1 and replies[0]["presentedEvidence"]["id"] == "E01"
    assert session.game_minute == 840 + session.case.time_costs["interview"]
    assert session.state_version == 2


def test_present_evidence_without_responder_does_not_change_state(call, session):
    result = call(
        INVESTIGATOR, "present_evidence", requestId="m-1", npcId="taeseok", evidenceId="E01"
    )
    assert outcome(result)["value"]["status"] == "failed"
    assert outcome(result)["value"]["error"]["code"] == "RESPONSE_UNAVAILABLE"
    assert (session.game_minute, session.state_version) == (840, 1)


def test_npc_cannot_use_investigator_tool(call, session):
    result = call(HARIN, "present_evidence", requestId="m-2", npcId="yeojin", evidenceId="E01")
    assert outcome(result)["error"]["code"] == "FORBIDDEN"
    assert session.state_version == 1


def test_session_mismatch_is_tool_error(session, contract):
    payload = {"name": "get_world_state", "arguments": {"sessionId": "old-session"}}
    result = call_game_tool(session, INVESTIGATOR, payload)
    contract(result, "VersionedResult", schema="mcp")
    assert result["outcome"]["error"]["code"] == "SESSION_MISMATCH"


def test_unknown_principal_is_forbidden(session):
    payload = {"name": "get_world_state", "arguments": {"sessionId": "s-1"}}
    for principal in (Principal.npc("ghost"), Principal("npc"), Principal("judge")):
        result = call_game_tool(session, principal, payload)
        assert result["outcome"]["error"]["code"] == "FORBIDDEN"


def test_tools_outside_mock_are_forbidden(session, contract):
    payload = {"name": "get_npc_memory", "arguments": {"sessionId": "s-1", "npcId": "haewon"}}
    result = call_game_tool(session, HARIN, payload)
    contract(result, "VersionedResult", schema="mcp")
    assert result["outcome"]["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {"name": ["get_world_state"], "arguments": {"sessionId": "s-1"}},
        {"name": "delete_case", "arguments": {"sessionId": "s-1"}},
        {"name": "get_world_state"},
        {"name": "get_world_state", "arguments": []},
        {"name": "get_world_state", "arguments": {}},
        {"name": "get_world_state", "arguments": {"sessionId": None}},
        {"name": "get_world_state", "arguments": {"sessionId": "s-1", "npcId": "haewon"}},
        {"name": "get_world_state", "arguments": {"sessionId": "s-1"}, "principal": "npc"},
        {"name": "get_accessible_evidence", "arguments": {"sessionId": "s-1", "evidenceId": 1}},
        {
            "name": "present_evidence",
            "arguments": {"sessionId": "s-1", "requestId": "m-1", "npcId": "taeseok"},
        },
    ],
)
def test_malformed_calls_are_rejected_without_exceptions(session, payload):
    result = call_game_tool(session, INVESTIGATOR, payload)
    assert result["outcome"]["kind"] == "error"
    assert result["outcome"]["error"]["code"] == "INVALID_REQUEST"
    assert session.state_version == 1


def test_tool_actions_and_http_actions_share_one_receipt_log(call, session):
    """MCP 도구와 HTTP 행동이 같은 요청 ID를 쓰면 같은 중복 규칙이 적용된다."""
    http = {
        "sessionId": "s-1",
        "requestId": "m-1",
        "action": {"type": "travel", "locationId": "cafe"},
    }
    assert session.act(http)["status"] == "accepted"
    result = call(
        INVESTIGATOR, "present_evidence", requestId="m-1", npcId="haewon", evidenceId="E01"
    )
    assert outcome(result)["value"]["error"]["code"] == "REQUEST_CONFLICT"


def test_action_result_finds_own_mcp_rejection_without_changing_state(call, session):
    rejected = call(
        INVESTIGATOR, "present_evidence", requestId="m-1", npcId="taeseok", evidenceId="E04"
    )
    before = session.to_snapshot()
    value = outcome(call(INVESTIGATOR, "get_action_result", requestId="m-1"))["value"]
    assert value == {
        "status": "found",
        "receipt": {
            "status": "rejected",
            "requestId": "m-1",
            "error": outcome(rejected)["value"]["error"],
        },
    }
    assert session.to_snapshot() == before


def test_action_result_finds_notebook_record_written_over_mcp(call, session):
    arguments = {
        "requestId": "m-note",
        "causationEventId": session.public_state()["events"][0]["eventId"],
        "record": {
            "kind": "inference",
            "summary": "자백서의 시각을 확인해야 한다.",
            "basisRefs": [{"type": "evidence", "id": "E01"}],
        },
    }
    written = outcome(call(INVESTIGATOR, "add_investigation_record", **arguments))["value"]
    value = outcome(call(INVESTIGATOR, "get_action_result", requestId="m-note"))["value"]
    assert value == {"status": "found", "receipt": {**written, "replayed": True}}


def test_action_result_is_unconfirmed_without_record_or_for_other_actor(call, session):
    call(INVESTIGATOR, "present_evidence", requestId="m-1", npcId="taeseok", evidenceId="E04")
    for principal, request_id in ((INVESTIGATOR, "never"), (HARIN, "m-1")):
        value = outcome(call(principal, "get_action_result", requestId=request_id))["value"]
        assert value == {"status": "unconfirmed"}


def test_action_result_rejects_http_request_lookup(call, session):
    """HTTP로 보낸 요청은 처음 경로에서 결과를 확인한다(#61 2절). MCP 조회로 섞어 쓰지 않는다."""
    action = {"type": "travel", "locationId": "cafe"}
    session.act({"sessionId": session.session_id, "requestId": "h-1", "action": action})
    result = call(INVESTIGATOR, "get_action_result", requestId="h-1")
    assert outcome(result)["error"]["code"] == "REQUEST_CONFLICT"


def test_action_result_rejects_bad_arguments(call, session):
    payload = {"name": "get_action_result", "arguments": {"sessionId": "s-1"}}
    result = call_game_tool(session, INVESTIGATOR, payload)
    assert outcome(result)["error"]["code"] == "INVALID_REQUEST"
