"""확정 판정 뒤 주민 마지막 대사(#84).

반응기는 A의 #83 생성 대신 테스트용 함수와 화면 확인용 Mock을 쓴다. 실제 생성 연동은 #39에서 확인한다.
"""

import threading
import time

import pytest
from app.api.routes import COOKIE_NAME
from app.game.case_data import load_case
from app.game.mock_responder import mock_ending_reactor, mock_responder
from app.main import create_app
from fastapi.testclient import TestClient

CASE = load_case("case-01")
FALLBACK = {key: value["reactionFallback"] for key, value in CASE.deduction.endings.items()}


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "game.sqlite3"


def client_for(db_path, reactor=None):
    return TestClient(create_app(db_path, mock_responder, ending_reactor=reactor))


def act(client, state, request_id, action):
    response = client.post(
        "/api/actions",
        json={"sessionId": state["sessionId"], "requestId": request_id, "action": action},
    )
    return response.json()


def play(client, npc_ids, claims=()):
    """npc_ids 순서로 주민을 찾아가 질문한 뒤 최종 보고서를 낸다."""
    state = client.get("/api/session").json()
    for index, npc_id in enumerate(npc_ids):
        location = next(n["locationId"] for n in state["residents"] if n["id"] == npc_id)
        state = act(client, state, f"go-{index}", {"type": "travel", "locationId": location})[
            "state"
        ]
        text = "그날 저녁에 무엇을 보셨나요?"
        body = act(
            client, state, f"ask-{index}", {"type": "question", "npcId": npc_id, "text": text}
        )
        assert body["result"]["status"] == "accepted"
        state = body["state"]
    body = act(client, state, "report", {"type": "submit_deduction", "claims": list(claims)})
    assert body["result"]["status"] == "accepted"
    return body["state"], body["result"]["verdict"]


def reactions(client, state):
    return client.post("/api/deduction/reactions", json={"sessionId": state["sessionId"]})


# 계약 `EndingReaction`에 맞지 않는 반응기 결과. 모두 그 주민의 기본 대사로 바뀌어야 한다.
BROKEN_REACTIONS = {
    "wrong-verdict": {"verdictId": "verdict-other"},
    "blank": {"text": "   "},
    "extra-field": {"ending": "true"},
    "status-list": {"status": ["generated"]},
    "status-object": {"status": {"value": "generated"}},
    "status-unknown": {"status": "proposed"},
    "npc-list": {"npcId": ["taeseok"]},
    "text-number": {"text": 3},
    "basis-not-list": {"basisRefs": {"type": "memory", "id": "m-1"}},
    "basis-item-string": {"basisRefs": ["memory:m-1"]},
    "basis-item-missing-id": {"basisRefs": [{"type": "memory"}]},
    "basis-item-extra-field": {"basisRefs": [{"type": "memory", "id": "m-1", "note": "x"}]},
    "basis-item-unknown-type": {"basisRefs": [{"type": "rumor", "id": "m-1"}]},
    "basis-item-type-list": {"basisRefs": [{"type": ["memory"], "id": "m-1"}]},
    "basis-item-bad-id": {"basisRefs": [{"type": "memory", "id": "-m 1"}]},
}


class Recorder:
    """받은 요청을 남기고, 주민별로 정한 동작을 한다."""

    def __init__(self, behaviour=None):
        self.requests = []
        self.behaviour = behaviour or {}

    def __call__(self, request):
        self.requests.append(request)
        action = self.behaviour.get(request["npcId"], "ok")
        if action == "raise":
            raise TimeoutError("모델 시간 초과")
        reaction = mock_ending_reactor(request)
        if action in BROKEN_REACTIONS:
            reaction.update(BROKEN_REACTIONS[action])
        elif action == "fallback":
            reaction = {**reaction, "status": "fallback", "text": "A 기본 대사"}
        elif action == "with-basis":
            reaction["basisRefs"] = [{"type": "memory", "id": "mem-haewon.1"}]
        return reaction


def test_reactions_need_a_verdict(db_path):
    with client_for(db_path, Recorder()) as client:
        state = client.get("/api/session").json()
        response = reactions(client, state)
        assert response.status_code == 403
        assert response.json()["result"]["error"]["code"] == "UNAVAILABLE"
        assert client.get("/api/deduction").json()["reactions"] is None


def test_generated_reactions_follow_interview_order_and_are_saved_once(db_path, contract):
    reactor = Recorder()
    with client_for(db_path, reactor) as client:
        state, verdict = play(client, ["haewon", "taeseok"])
        before = client.get("/api/deduction").json()
        assert before["reactions"] is None
        assert before["verdict"]["reactionStatus"] == "pending"

        first = reactions(client, state)
        assert first.status_code == 200
        body = first.json()
        assert body["verdictId"] == verdict["verdictId"]
        assert body["reactionStatus"] == "generated"
        assert [item["npcId"] for item in body["reactions"]] == ["haewon", "taeseok"]
        assert all(set(item) == {"npcId", "status", "text"} for item in body["reactions"])
        assert all(item["text"].startswith("[Mock 응답]") for item in body["reactions"])

        # 다시 요청하거나 판정 화면을 다시 열어도 같은 대사이고 반응기를 다시 부르지 않는다.
        assert reactions(client, state).json() == body
        assert len(reactor.requests) == 2
        after = client.get("/api/deduction").json()
        contract(after["verdict"], "Verdict")
        assert after["verdict"] == {**verdict, "reactionStatus": "generated"}
        assert after["reactions"] == body["reactions"]
        # 마지막 대사는 공개 상태를 바꾸지 않는다.
        assert client.get("/api/session").json() == state


def test_reactor_request_carries_only_verdict_and_own_interview(db_path, contract):
    reactor = Recorder()
    with client_for(db_path, reactor) as client:
        state, verdict = play(client, ["yeojin", "seonwoo"])
        reactions(client, state)
    assert [request["npcId"] for request in reactor.requests] == ["yeojin", "seonwoo"]
    for request in reactor.requests:
        assert set(request) == {
            "sessionId",
            "caseId",
            "caseVersion",
            "npcId",
            "verdict",
            "previousTurns",
            "approvedStatements",
        }
        assert (request["sessionId"], request["caseVersion"]) == (
            state["sessionId"],
            CASE.case_version,
        )
        contract(request["verdict"], "Verdict")
        assert request["verdict"] == verdict
        assert request["previousTurns"] == state["interviews"][request["npcId"]]
        assert request["approvedStatements"] == []
        contract(mock_ending_reactor(request), "EndingReaction")


@pytest.mark.parametrize("failure", ["raise", *BROKEN_REACTIONS])
def test_failed_reaction_uses_ending_fallback_for_that_resident_only(db_path, failure):
    reactor = Recorder({"taeseok": failure})
    with client_for(db_path, reactor) as client:
        state, verdict = play(client, ["haewon", "taeseok"])
        body = reactions(client, state).json()
        assert body["reactionStatus"] == "fallback"
        haewon, taeseok = body["reactions"]
        assert haewon["status"] == "generated"
        assert taeseok == {
            "npcId": "taeseok",
            "status": "fallback",
            "text": FALLBACK["incomplete"],
        }
        # 대사가 실패해도 판정 ID·엔딩·주장 입증 상태는 그대로다.
        saved = client.get("/api/deduction").json()["verdict"]
        assert saved == {**verdict, "reactionStatus": "fallback"}


def test_valid_basis_refs_are_accepted_but_not_sent_to_browser(db_path, contract):
    reactor = Recorder({"haewon": "with-basis"})
    contract(
        reactor({"npcId": "haewon", "verdict": {"verdictId": "v-1", "ending": "true"}}),
        "EndingReaction",
    )
    with client_for(db_path, reactor) as client:
        state, _ = play(client, ["haewon"])
        body = reactions(client, state).json()
        assert body["reactionStatus"] == "generated"
        assert set(body["reactions"][0]) == {"npcId", "status", "text"}


def test_concurrent_requests_call_reactor_once(db_path):
    started = threading.Event()
    release = threading.Event()
    calls = []

    def slow_reactor(request):
        calls.append(request["npcId"])
        started.set()
        release.wait(5)
        return mock_ending_reactor(request)

    with client_for(db_path, slow_reactor) as client:
        state, _ = play(client, ["haewon"])
        results = []

        def send():
            results.append(reactions(client, state))

        threads = [threading.Thread(target=send) for _ in range(3)]
        threads[0].start()
        assert started.wait(5)
        for thread in threads[1:]:
            thread.start()
        time.sleep(0.2)  # 나머지 요청이 진행 중인 생성에 합류할 시간
        release.set()
        for thread in threads:
            thread.join(5)

        assert calls == ["haewon"]
        assert [response.status_code for response in results] == [200, 200, 200]
        bodies = [response.json() for response in results]
        assert all(body == bodies[0] for body in bodies)
        assert bodies[0]["reactionStatus"] == "generated"
        # 생성이 끝난 뒤의 요청도 저장된 대사를 돌려주고 반응기를 다시 부르지 않는다.
        assert reactions(client, state).json() == bodies[0]
        assert calls == ["haewon"]


def test_reactor_own_fallback_is_kept(db_path):
    with client_for(db_path, Recorder({"haewon": "fallback"})) as client:
        state, _ = play(client, ["haewon"])
        body = reactions(client, state).json()
        assert body["reactionStatus"] == "fallback"
        assert body["reactions"] == [
            {"npcId": "haewon", "status": "fallback", "text": "A 기본 대사"}
        ]


@pytest.mark.parametrize(
    ("claims", "ending"),
    [
        ([], "incomplete"),
        ([{"claimType": "culprit", "valueId": "taeseok", "basisRefs": []}], "bad"),
    ],
)
def test_without_reactor_every_resident_gets_ending_fallback(db_path, claims, ending):
    with client_for(db_path, None) as client:
        state, verdict = play(client, ["haewon", "seonwoo"], claims)
        assert verdict["ending"] == ending
        body = reactions(client, state).json()
        assert body["reactionStatus"] == "fallback"
        assert body["reactions"] == [
            {"npcId": npc_id, "status": "fallback", "text": FALLBACK[ending]}
            for npc_id in ("haewon", "seonwoo")
        ]


def test_no_interviewed_resident_means_no_reactions(db_path):
    reactor = Recorder()
    with client_for(db_path, reactor) as client:
        state, _ = play(client, [])
        body = reactions(client, state).json()
        assert body["reactions"] == []
        assert body["reactionStatus"] == "fallback"
        assert reactor.requests == []


def test_reactions_survive_restart(db_path):
    with client_for(db_path, Recorder()) as client:
        state, _ = play(client, ["haewon"])
        saved = reactions(client, state).json()
        cookie = client.cookies.get(COOKIE_NAME)
    other = Recorder()
    with client_for(db_path, other) as restarted:
        restarted.cookies.set(COOKIE_NAME, cookie)
        assert restarted.get("/api/deduction").json()["reactions"] == saved["reactions"]
        assert reactions(restarted, state).json() == saved
        assert other.requests == []


def test_new_investigation_starts_without_reactions(db_path):
    with client_for(db_path, Recorder()) as client:
        state, _ = play(client, ["haewon"])
        reactions(client, state)
        fresh = client.post("/api/session").json()
        data = client.get("/api/deduction").json()
        assert (data["verdict"], data["reactions"]) == (None, None)
        stale = reactions(client, state)
        assert stale.status_code == 409
        assert stale.json()["result"]["error"]["code"] == "SESSION_MISMATCH"
        assert reactions(client, fresh).status_code == 403


@pytest.mark.parametrize(
    "body",
    [[], {}, {"sessionId": "x", "extra": 1}, "text"],
)
def test_malformed_reaction_request_is_invalid(db_path, body):
    with client_for(db_path, Recorder()) as client:
        client.get("/api/session")
        response = client.post("/api/deduction/reactions", json=body)
        assert response.status_code == 400
        assert response.json()["result"]["error"]["code"] == "INVALID_REQUEST"


def test_session_mismatch_is_rejected(db_path):
    with client_for(db_path, Recorder()) as client:
        play(client, ["haewon"])
        response = client.post("/api/deduction/reactions", json={"sessionId": "someone-else"})
        assert response.status_code == 409


def test_ending_payload_hides_fallback_line(db_path):
    with client_for(db_path, Recorder()) as client:
        play(client, [])
        ending = client.get("/api/deduction").json()["ending"]
        assert set(ending) == {"title", "text"}
