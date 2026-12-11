"""#5 게임 측 계약 예시(`shared/contracts/game/examples`)와 실제 서버 동작의 회귀 검사.

예시를 바꾸지 않고 서버 동작이 달라지면 이 검사가 실패한다. 의도한 변경이면 예시와
계약 README를 함께 고치고 A(김민경)의 검토를 받는다.
"""

import copy
import json
from pathlib import Path

import pytest
from app.api.routes import COOKIE_NAME
from app.game.npc_share import case_fragments, request_share
from app.game.session import CursorError, GameSession, error
from app.main import create_app
from app.mcp.game_tools import Principal, call_game_tool
from fastapi.testclient import TestClient

EXAMPLES = Path(__file__).resolve().parents[3] / "shared" / "contracts" / "game" / "examples"


def load(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


HTTP = load("http-actions.json")
TOOLS = load("game-tools.json")


def failing_responder(context):
    raise RuntimeError("응답기 장애 예시")


@pytest.fixture(scope="module")
def played(tmp_path_factory, case):
    """http-actions.json의 단계를 실제 HTTP 서버로 재생하고 단계별 응답을 돌려준다."""
    db_path = tmp_path_factory.mktemp("examples") / "game.sqlite3"
    replies = HTTP["responderReplies"]

    def responder(context):
        return replies[context["action"]["type"]]

    healthy = create_app(db_path, responder)
    healthy.state.store.save(GameSession.new(case, HTTP["sessionId"]))
    broken = create_app(db_path, failing_responder)
    responses = []
    with TestClient(healthy) as client, TestClient(broken) as failing:
        for runner in (client, failing):
            runner.cookies.set(COOKIE_NAME, HTTP["sessionId"])
        for step in HTTP["steps"]:
            runner = client if step["responder"] == "ok" else failing
            responses.append(runner.post("/api/actions", json=step["request"]))
        final_state = client.get("/api/session").json()
    session = healthy.state.store.load(case, HTTP["sessionId"])
    return responses, final_state, session


def test_new_session_example_matches_server(case):
    example = load("session-new.json")["response"]
    assert GameSession.new(case, example["sessionId"]).public_state() == example


@pytest.mark.parametrize("index", range(len(HTTP["steps"])), ids=[s["name"] for s in HTTP["steps"]])
def test_http_action_example_matches_server(played, index, contract):
    step = HTTP["steps"][index]
    response = played[0][index].json()
    contract(response, "ActionResponse")
    expect = step["expect"]
    state = response["state"]
    assert played[0][index].status_code == expect["httpStatus"]
    assert response["result"] == expect["result"]
    assert {
        "locationId": state["locationId"],
        "gameMinute": state["gameMinute"],
        "stateVersion": state["stateVersion"],
        "eventIds": [event["eventId"] for event in state["events"]],
    } == expect["state"]


def test_http_final_state_example_matches_server(played):
    assert played[1] == HTTP["finalState"]


def principal(raw):
    if raw["role"] == "investigator":
        return Principal.investigator()
    return Principal.npc(raw["npcId"])


@pytest.mark.parametrize(
    "example", TOOLS["examples"], ids=[example["name"] for example in TOOLS["examples"]]
)
def test_game_tool_example_matches_mock(played, example, contract):
    """도구 예시는 http-actions.json의 최종 상태에서 호출한다. 공개 상태를 바꾸는 예시는 없다.

    규칙상 거절(`present_evidence` 미획득 증거)은 재전송에 대비해 요청 기록에만 남는다.
    """
    session = played[2]
    before = session.public_state()
    contract(example["call"], "Call", schema="mcp")
    result = call_game_tool(session, principal(example["principal"]), example["call"])
    assert result == example["result"]
    assert session.public_state() == before


CURSOR = load("event-cursor.json")


@pytest.fixture(scope="module")
def cursor_session(case):
    session = GameSession.new(case, CURSOR["sessionId"])
    for request in CURSOR["setup"]:
        result = session.act(request, lambda context: CURSOR["responderReply"])
        assert result["status"] == "accepted"
    return session


@pytest.mark.parametrize(
    "query", CURSOR["queries"], ids=[query["name"] for query in CURSOR["queries"]]
)
def test_event_cursor_example_matches_server(cursor_session, query, contract):
    """#61 4-3 커서 조회 예시. 돌려준 이벤트는 공통 계약 GameEvent 형식이다."""
    try:
        page = cursor_session.event_page(query["viewer"], query["afterSequence"], query["limit"])
    except CursorError as exc:
        assert "error" in query and error(exc.code) == query["error"]
        return
    assert page == query["response"]
    for event in page["events"]:
        contract(event, "GameEvent")


SHARE = load("npc-share.json")


@pytest.fixture(scope="module")
def share_run(case):
    """npc-share.json의 설정·단계를 실제 세션 규칙으로 재생한다(#82 합의 1: 같은 장소 전달)."""
    session = GameSession.new(case, SHARE["sessionId"])
    for request in SHARE["setup"]:
        assert session.act(request)["status"] == "accepted"

    def fragments(game_session, sender, cause_id):
        return [
            {"candidate": copy.deepcopy(item["candidate"]), "summary": item["summary"]}
            for item in SHARE["fragments"]
            if item["senderNpcId"] == sender
        ]

    outputs = []
    for step in SHARE["steps"]:
        call, who = step["call"], principal(step["principal"])
        if call["name"] == "send_message":
            outputs.append(
                request_share(
                    session, who.npc_id, call["arguments"], lambda: True, fragments=fragments
                )
            )
        else:
            outputs.append(call_game_tool(session, who, call))
    return session, outputs


@pytest.mark.parametrize(
    "index", range(len(SHARE["steps"])), ids=[step["name"] for step in SHARE["steps"]]
)
def test_npc_share_example_matches_server(share_run, index, contract):
    step = SHARE["steps"][index]
    contract(step["call"], "Call", schema="mcp")
    expected = step.get("receipt", step.get("result"))
    assert share_run[1][index] == expected
    if "receipt" in step:
        contract(expected, "WriteReceipt", "mcp")


def test_npc_share_example_event_reaches_only_recipient(share_run, contract):
    session = share_run[0]
    shared = [
        event
        for event in session.event_page("seonwoo", 0, 200)["events"]
        if event["type"] == "information_shared"
    ]
    assert shared == SHARE["recipientEvents"]
    for event in shared:
        contract(event, "GameEvent")
    for viewer in ("haewon", "taeseok", "yeojin"):
        events = session.event_page(viewer, 0, 200)["events"]
        assert all(event["type"] != "information_shared" for event in events)


def test_npc_share_example_fragments_match_case_supply(case):
    """npc-share.json의 발췌 공급값이 사건 데이터 공급(`case_fragments`, #139)과 같다.

    예시는 회귀 비교를 위해 공급값을 고정해 두었다. 같은 발신 주민이 실제 게임에서 그 발췌를
    후보로 받을 수 있는지, 승인 이벤트에 남을 문장이 사건 데이터와 같은지를 확인한다.
    E04는 처음에 아무도 모르므로, 조사관이 E04를 확보해 발신 주민에게 제시한 뒤의 공급을 본다.
    """
    session = GameSession.new(case, SHARE["sessionId"])
    for index, action in enumerate(
        [{"type": "travel", "locationId": "archive"}, {"type": "inspect", "objectId": "call"}]
    ):
        request = {"sessionId": SHARE["sessionId"], "requestId": f"f-{index}", "action": action}
        assert session.act(request)["status"] == "accepted"
    expected = {}
    for item in SHARE["fragments"]:
        expected.setdefault(item["senderNpcId"], []).append(
            {"candidate": item["candidate"], "summary": item["summary"]}
        )
    for sender, fragments in expected.items():
        evidence_ids = {item["candidate"]["sourceRef"]["id"] for item in fragments}
        location = session.npc_location(sender)
        if session.location_id != location:
            travel = {"type": "travel", "locationId": location}
            request = {
                "sessionId": SHARE["sessionId"],
                "requestId": f"t-{sender}",
                "action": travel,
            }
            assert session.act(request)["status"] == "accepted"
        for evidence_id in sorted(evidence_ids):
            present = {"type": "present_evidence", "npcId": sender, "evidenceId": evidence_id}
            request = {
                "sessionId": SHARE["sessionId"],
                "requestId": f"p-{sender}-{evidence_id}",
                "action": present,
            }
            assert session.act(request, lambda context: "봤습니다.")["status"] == "accepted"
        supplied = case_fragments(session, sender, "")
        for fragment in fragments:
            assert fragment in supplied
