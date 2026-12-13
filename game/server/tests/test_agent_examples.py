"""#80 B 측 호환성 검증: A(김민경)의 공통 예시(`shared/contracts/npc/examples`)를 게임 서버와 대조한다.

B의 예시(`shared/contracts/game/examples`)는 `test_contract_examples.py`가, A의 `deduction.json`과
`e09-disclosure.json`은 `test_deduction.py`·`test_investigation.py`가 이미 본다. 이 파일은 나머지
A 예시(`case-01-npc.json`·`host-protocol.json`·`official-statements.json`·`session-initialization.json`)를
실제 서버 동작과 맞춰 본다.

- 사건 ID·사건 버전·NPC ID가 서버 사건 데이터·화면 그림과 같다.
- A가 받는 면담 문맥·NPC 전달 요청·승인 이벤트·이벤트 커서·공개 요약·공식 진술 기록의 필드가 서버 출력과 같다.
- A 예시의 오류 코드·결과 조회 상태가 서버가 내는 값 안에 있다.

A 예시 파일은 고치지 않는다. 차이가 생기면 이 검사가 실패하고, 어느 쪽을 맞출지는 A와 정한다.
"""

import copy
import json
from pathlib import Path

import pytest
from app.game.npc_share import case_fragments, request_share
from app.game.session import ERROR_MESSAGES, NPC_ACTION_TYPES, GameSession
from app.mcp.game_tools import TOOL_ERROR_MESSAGES

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "shared" / "contracts" / "npc" / "examples"
CHARACTERS = ROOT / "game" / "client" / "assets" / "case-01" / "characters"
SESSION_ID = "joint-demo"


def load(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


NPC = load("case-01-npc")
HOST = load("host-protocol")
STATEMENTS = load("official-statements")
INIT = load("session-initialization")


class Play:
    """A 예시의 장면(해원에게 E04 제시 → 선우가 카페로 와서 전달받음)을 서버에서 재현한다."""

    def __init__(self, case):
        self.session = GameSession.new(case, SESSION_ID)
        self.contexts = []
        self.count = 0

    def responder(self, context):
        self.contexts.append(copy.deepcopy(context))
        return "그 기록은 처음 봅니다."

    def act(self, action):
        self.count += 1
        request = {"sessionId": SESSION_ID, "requestId": f"r-{self.count}", "action": action}
        result = self.session.act(request, self.responder)
        assert result["status"] == "accepted", result
        return result

    def last_seen(self, npc_id):
        return self.session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]

    def npc_action(self, npc_id, request_id, action):
        arguments = {
            "sessionId": SESSION_ID,
            "requestId": request_id,
            "causationEventId": self.last_seen(npc_id),
            "action": action,
        }
        return self.session.request_npc_action(npc_id, arguments)


@pytest.fixture(scope="module")
def play(case):
    """조사관이 진료소(선우)를 거쳐 기록관에서 E04를 얻고 카페의 해원에게 제시한다."""
    run = Play(case)
    run.act({"type": "travel", "locationId": "clinic"})
    run.act({"type": "travel", "locationId": "archive"})
    assert run.act({"type": "inspect", "objectId": "call"})["evidenceId"] == "E04"
    run.act({"type": "travel", "locationId": run.session.npc_location("haewon")})
    run.act({"type": "present_evidence", "npcId": "haewon", "evidenceId": "E04"})
    return run


# ---------- 사건·NPC 식별 ----------


def test_case_identity_matches_server(case):
    for document in (NPC["seed"], NPC["interview"], INIT["request"], INIT["response"]):
        assert (document["caseId"], document["caseVersion"]) == (case.case_id, case.case_version)
    # 버전 불일치 예시는 서버의 현재 사건 버전과 달라야 거절 예시가 된다.
    assert INIT["versionMismatch"]["request"]["caseVersion"] != case.case_version
    assert INIT["versionMismatch"]["response"]["error"]["code"] == "STALE_STATE"


def test_npc_ids_match_case_residents_and_art(case):
    residents = {resident.id for resident in case.residents}
    assert set(NPC["seed"]["npcs"]) == residents
    for npc_id, seed in NPC["seed"]["npcs"].items():
        assert seed["profile"]["npcId"] == npc_id
        for relation in seed["relationships"]:
            assert {relation["fromNpcId"], relation["toActorId"]} <= residents
        for candidate in seed["shareCandidates"]:
            assert candidate["recipientNpcId"] in residents
    # 화면은 사건 데이터의 `portrait`로 초상화와 지도용 그림을 찾는다(view.js `person`).
    for resident in case.residents:
        name = resident.portrait or resident.id
        assert (CHARACTERS / "portraits" / f"{name}.png").is_file()
        assert (CHARACTERS / "sprites" / name / "south.png").is_file()


# ---------- 면담 문맥 ----------


def test_interview_context_fields_match_example(play, contract):
    """A가 받는 면담 문맥의 필드가 서버가 실제로 넘기는 문맥과 같다.

    서버는 #129 이후 `statementCandidates`를 더 넘긴다. 예시의 증거 본문은 설명용 값이라 필드만 비교한다.
    """
    example = NPC["interview"]
    context = play.contexts[-1]
    assert set(context) - set(example) == {"statementCandidates"}
    assert set(example) <= set(context)
    assert set(context["presentedEvidence"]) == set(example["presentedEvidence"])
    for key in ("npcId", "action", "locationId"):
        assert context[key] == example[key]
    assert context["presentedEvidence"]["id"] == example["presentedEvidence"]["id"]
    contract(example, "InterviewContext", schema="agent")
    contract(
        {k: v for k, v in context.items() if k != "statementCandidates"},
        "InterviewContext",
        "agent",
    )


# ---------- NPC 정보 전달 ----------


@pytest.fixture(scope="module")
def shared(play):
    """A의 `expectedShare` 인자를 원인 이벤트·상태 버전만 실제 값으로 바꿔 서버에 보낸다."""
    moved = play.npc_action("seonwoo", "r-seonwoo-move", {"type": "move", "locationId": "cafe"})
    assert moved["status"] == "accepted"
    arguments = copy.deepcopy(NPC["expectedShare"]["arguments"])
    arguments["causationEventId"] = play.last_seen("haewon")
    arguments["expectedStateVersion"] = play.session.state_version
    receipt = request_share(
        play.session, "haewon", arguments, lambda: True, fragments=case_fragments
    )
    replay = request_share(
        play.session, "haewon", arguments, lambda: True, fragments=case_fragments
    )
    events = [
        event
        for event in play.session.event_page("seonwoo", 0, 200)["events"]
        if event["type"] == "information_shared"
    ]
    return receipt, replay, events


def test_expected_share_is_supplied_and_accepted(play, shared):
    candidate = NPC["expectedShare"]["arguments"]["candidate"]
    supplied = case_fragments(play.session, "haewon", play.last_seen("haewon"))
    assert candidate in [item["candidate"] for item in supplied]
    receipt, replay, events = shared
    assert receipt["status"] == "accepted" and receipt["replayed"] is False
    assert replay == {**receipt, "replayed": True}
    assert len(events) == 1


def test_approved_share_event_matches_example(shared, contract):
    """서버 승인 이벤트의 `payload`가 A 예시와 같고, 서버 이벤트는 #78 확정 `GameEvent`를 만족한다.

    A 예시 `approvedEvent`는 봉투(`SharedInformationEvent`) 수준이라 `GameEvent` 필수 필드
    (`actorId`·`locationId`·`visibility`·`summary`)가 없다. 서버 이벤트는 그 필드를 더 갖는다.
    """
    example = NPC["approvedEvent"]
    event = shared[2][0]
    assert set(event) - set(example) == {"actorId", "locationId", "visibility", "summary"}
    assert set(example) <= set(event)
    assert event["payload"] == example["payload"]
    assert event["type"] == example["type"]
    assert event["requestId"] == example["requestId"]
    contract(example, "SharedInformationEvent")
    contract(event, "SharedInformationEvent")
    contract(event, "GameEvent")


# ---------- 호스트 프로토콜 ----------


def test_host_protocol_event_shapes_match_server(play, contract):
    session = play.session
    server_event = session.event_page("haewon", 0, 200)["events"][0]
    assert set(server_event) == set(HOST["event"])
    contract(HOST["event"], "GameEvent")
    assert set(session.public_state()["events"][-1]) == set(HOST["publicEvent"])
    contract(HOST["publicEvent"], "PublicEventSummary")
    page = session.event_page("haewon", session.latest_sequence, 50)
    assert set(page) == set(HOST["emptyPage"]["response"])
    assert page["events"] == [] and page["hasMore"] is False
    contract(HOST["emptyPage"]["response"], "EventCursorPage")


def test_host_protocol_codes_are_server_codes(contract):
    for item in HOST["failures"] + HOST["rejections"]:
        contract(item, "ActionResult")
        assert item["error"]["code"] in TOOL_ERROR_MESSAGES
    # 응답기 장애(`failed`)는 서버가 HTTP 행동에서 내는 코드와 같다.
    assert {item["error"]["code"] for item in HOST["failures"]} <= set(ERROR_MESSAGES)
    assert {item["application"] for item in HOST["failures"]} == {"not_sent", "unknown"}
    statuses = {result["outcome"]["value"]["status"] for result in HOST["lookup"]["results"]}
    # 서버는 같은 SQLite에서 원 요청을 찾으면 `found`, 못 찾으면 `unconfirmed`만 낸다(서버·계약 차이 2-3).
    # `pending`·`not_applied`는 A 클라이언트가 처리할 수 있어야 하는 계약 값이다.
    assert {"found", "unconfirmed"} <= statuses
    for result in HOST["lookup"]["results"]:
        contract(result, "VersionedResult", schema="mcp")


# ---------- 공식 진술 ----------


def test_statement_actions_and_record_match_example(case, contract):
    """A 예시의 진술 행동 형식이 서버 NPC 행동과 같고, 서버 기록의 필드가 `approvedRecord`와 같다.

    A 예시는 CASE 01이 아닌 고정 값(`npc-witness`)이라 같은 형식의 CASE 01 후보로 재현한다.
    """
    for key in ("publish", "correct"):
        action = STATEMENTS[key]
        fields = NPC_ACTION_TYPES[action["type"]]
        assert fields <= set(action) - {"type"} <= fields | {"utterance"}
    for item in STATEMENTS["statementCandidates"]:
        contract(item, "StatementCandidate")

    run = Play(case)
    run.act({"type": "travel", "locationId": run.session.npc_location("haewon")})
    denial = run.npc_action(
        "haewon",
        "r-denial",
        {
            "type": "publish_statement",
            "statementCandidateId": "haewon-meeting-denial",
            # A 예시처럼 실제 표현을 함께 보낸다. 생략하면 기록에 `utterance`가 없다(#129 계약).
            "utterance": "그날 저녁에는 그분을 만나지 않았어요.",
        },
    )
    assert denial["status"] == "accepted", denial
    [record] = run.session.official_statements()
    assert set(record) == set(STATEMENTS["approvedRecord"])
    contract(record, "StatementRecord")
    contract(STATEMENTS["approvedRecord"], "StatementRecord")

    correction = run.npc_action(
        "haewon",
        "r-correction",
        {
            "type": "correct_statement",
            "statementId": record["statementId"],
            "statementCandidateId": "haewon-meeting-correction",
        },
    )
    assert correction["status"] == "accepted", correction
    corrected = run.session.official_statements()[-1]
    assert corrected["correctsStatementId"] == record["statementId"]
    contract(corrected, "StatementRecord")
