"""#82 합의 5: 사건 데이터의 전달 발췌로 NPC 간 전달 후보를 공급한다(`case_fragments`).

발신 NPC가 처음부터 아는 발췌(`knownBy`)와 조사관이 그 NPC에게 제시한 증거의 발췌
(`openedByPresentation`)만 후보가 된다. 실행 조건(같은 장소)과 중복 처리는 test_npc_share가 본다.
"""

import copy
import json
from itertools import count

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case
from app.game.npc_share import case_fragments, request_share, share_candidates
from app.game.session import GameSession

SESSION_ID = "fragments"
RAW = json.loads((DATA_DIR / "case-01.json").read_text(encoding="utf-8"))
E09 = RAW["evidence"]["E09"]["fragments"]


def keys(fragments):
    return sorted(
        (item["candidate"]["fragmentId"], item["candidate"]["recipientNpcId"]) for item in fragments
    )


class Play:
    def __init__(self, case):
        self.session = GameSession.new(case, SESSION_ID)
        self.ids = count(1)

    def act(self, action):
        request = {"sessionId": SESSION_ID, "requestId": f"r-{next(self.ids)}", "action": action}
        result = self.session.act(request, lambda context: "봤습니다.")
        assert result["status"] == "accepted", result
        return result

    def last_seen(self, npc_id):
        return self.session.event_page(npc_id, 0, 200)["events"][-1]["eventId"]

    def present_e04_to_taeseok(self):
        self.act({"type": "travel", "locationId": "archive"})
        self.act({"type": "inspect", "objectId": "call"})
        self.act({"type": "travel", "locationId": "square"})
        self.act({"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E04"})


@pytest.fixture
def play(case):
    return Play(case)


def test_direct_knowledge_opens_e09_fragments_without_presentation(play):
    session = play.session
    # 선우는 두 발췌를 모두 안다. 신원 발췌는 선우만 넘길 수 있다.
    assert keys(case_fragments(session, "seonwoo", "")) == [
        ("e09-identity", "haewon"),
        ("e09-identity", "taeseok"),
        ("e09-identity", "yeojin"),
        ("e09-protection", "taeseok"),
        ("e09-protection", "yeojin"),
    ]
    # 해원은 생존·인계 발췌만 안다. 이미 아는 선우에게는 후보를 내지 않는다.
    assert keys(case_fragments(session, "haewon", "")) == [
        ("e09-protection", "taeseok"),
        ("e09-protection", "yeojin"),
    ]
    # E04는 네 주민 모두 처음에는 모른다.
    assert case_fragments(session, "taeseok", "") == []
    assert case_fragments(session, "yeojin", "") == []
    assert case_fragments(session, "nobody", "") == []


def test_summary_comes_from_evidence_fragment_and_npc_sees_only_candidate(play):
    fragments = case_fragments(play.session, "seonwoo", "")
    identity = next(f for f in fragments if f["candidate"]["fragmentId"] == "e09-identity")
    assert identity["summary"] == E09["e09-identity"]
    assert identity["candidate"]["sourceRef"] == {"type": "evidence", "id": "E09"}
    play.act({"type": "travel", "locationId": "clinic"})  # 선우가 볼 원인 이벤트
    visible = share_candidates(play.session, "seonwoo", play.last_seen("seonwoo"), case_fragments)
    assert all("summary" not in candidate for candidate in visible)
    assert len(visible) == len(fragments)


def test_presenting_evidence_opens_its_fragment_and_share_follows_same_location(play, contract):
    play.present_e04_to_taeseok()
    session = play.session
    assert keys(case_fragments(session, "taeseok", "")) == [
        ("e04-time-contradiction", "haewon"),
        ("e04-time-contradiction", "seonwoo"),
        ("e04-time-contradiction", "yeojin"),
    ]
    # 제시는 면담 상대에게만 보인다. 해원에게는 E04 후보가 없다.
    assert all(
        f["candidate"]["fragmentId"] != "e04-time-contradiction"
        for f in case_fragments(session, "haewon", "")
    )

    cause = play.last_seen("taeseok")
    candidate = {
        "recipientNpcId": "yeojin",
        "fragmentId": "e04-time-contradiction",
        "sourceRef": {"type": "evidence", "id": "E04"},
    }
    arguments = {
        "sessionId": SESSION_ID,
        "requestId": "s-1",
        "causationEventId": cause,
        "candidate": candidate,
    }
    apart = request_share(session, "taeseok", arguments, lambda: True, fragments=case_fragments)
    assert apart["error"]["code"] == "NOT_HERE"

    move = {
        "sessionId": SESSION_ID,
        "requestId": "m-1",
        "causationEventId": play.last_seen("yeojin"),
        "action": {"type": "move", "locationId": "square"},
    }
    assert session.request_npc_action("yeojin", move)["status"] == "accepted"
    receipt = request_share(
        session,
        "taeseok",
        {**arguments, "requestId": "s-2"},
        lambda: True,
        fragments=case_fragments,
    )
    assert receipt["status"] == "accepted"
    contract(receipt, "WriteReceipt", "mcp")
    event = next(
        e
        for e in session.event_page("yeojin", 0, 200)["events"]
        if e["type"] == "information_shared"
    )
    assert (
        event["payload"]["summary"]
        == RAW["evidence"]["E04"]["shareFragments"]["e04-time-contradiction"]["summary"]
    )
    # 전달받은 발췌는 다시 넘길 후보가 되지 않는다.
    assert case_fragments(session, "yeojin", "") == []


def test_fragment_closed_to_presentation_stays_closed(case):
    raw = copy.deepcopy(RAW)
    raw["evidence"]["E04"]["shareFragments"]["e04-time-contradiction"]["openedByPresentation"] = (
        False
    )
    play = Play(parse_case(raw))
    play.present_e04_to_taeseok()
    assert case_fragments(play.session, "taeseok", "") == []


def test_no_candidates_after_verdict(play):
    claims = [
        {
            "claimType": "culprit",
            "valueId": "haewon",
            "basisRefs": [{"type": "evidence", "id": "E01"}],
        }
    ]
    play.act({"type": "submit_deduction", "claims": claims})
    assert case_fragments(play.session, "seonwoo", "") == []


@pytest.mark.parametrize(
    ("evidence_id", "fragment_id", "change", "message"),
    [
        ("E09", "e09-identity", {"knownBy": ["nobody"]}, "주민"),
        ("E09", "e09-identity", {"openedByPresentation": "no"}, "참·거짓"),
        ("E09", "e09-identity", {"summary": "중복 문구"}, "summary"),
        ("E04", "e04-time-contradiction", {"summary": " "}, "summary"),
        ("E04", "e04-time-contradiction", {"extra": 1}, "필드"),
    ],
)
def test_broken_share_fragments_are_refused(evidence_id, fragment_id, change, message):
    raw = copy.deepcopy(RAW)
    raw["evidence"][evidence_id]["shareFragments"][fragment_id].update(change)
    with pytest.raises(CaseDataError, match=message):
        parse_case(raw)


def test_share_fragment_id_format_is_checked():
    raw = copy.deepcopy(RAW)
    shares = raw["evidence"]["E04"]["shareFragments"]
    shares["bad id"] = shares.pop("e04-time-contradiction")
    with pytest.raises(CaseDataError, match="형식"):
        parse_case(raw)
