"""#17 약속 이행 근거(A 12/13 제안: 특정 NPC에게 특정 증거를 제시하는 약속부터).

조사관은 약속(`promise`)에 보여 줄 증거(`promisedEvidenceId`)를 붙일 수 있다. 그 증거를 같은 주민에게
제시하면 서버가 제시 이벤트의 `payload.fulfilledPromiseEventId`에 원 약속 이벤트 ID를 남긴다. 약속 하나는
한 번만 이행되고, 자유 문장이나 다른 주민·다른 증거로는 이행되지 않는다.
"""

from itertools import count

import pytest
from app.game.session import GameSession

SID = "s-promise"


class Play:
    def __init__(self, case):
        self.session = GameSession.new(case, SID)
        self.ids = count(1)

    def act(self, action, expect="accepted"):
        request = {"sessionId": SID, "requestId": f"r-{next(self.ids)}", "action": action}
        result = self.session.act(request, lambda context: "알겠습니다.")
        assert result["status"] == expect, result
        return result

    def go_to(self, npc_id):
        location = self.session.npc_location(npc_id)
        if self.session.location_id != location:
            self.act({"type": "travel", "locationId": location})

    def event(self, event_id):
        return next(e for e in self.session._state["serverEvents"] if e["eventId"] == event_id)


@pytest.fixture
def play(case):
    play = Play(case)
    # E04(통화 기록)를 확보하고 태석에게 간다.
    play.act({"type": "travel", "locationId": "archive"})
    play.act({"type": "inspect", "objectId": "call"})
    play.go_to("taeseok")
    return play


def promise(play, evidence_id="E04", npc_id="taeseok", expect="accepted"):
    action = {"type": "promise", "npcId": npc_id, "text": "통화 기록을 보여 드리겠습니다."}
    if evidence_id is not None:
        action["promisedEvidenceId"] = evidence_id
    return play.act(action, expect)


def present(play, evidence_id="E04", npc_id="taeseok"):
    return play.act({"type": "present_evidence", "npcId": npc_id, "evidenceId": evidence_id})


def test_presenting_promised_evidence_links_original_promise(play, contract):
    promised = promise(play)
    shown = present(play)
    promise_event = play.event(promised["eventId"])
    present_event = play.event(shown["eventId"])
    assert promise_event["payload"]["action"]["promisedEvidenceId"] == "E04"
    assert present_event["payload"]["fulfilledPromiseEventId"] == promised["eventId"]
    # 면담 상대만 보는 이벤트다. 계약 GameEvent 형식이다.
    assert present_event["visibility"] == {"kind": "npc", "npcIds": ["taeseok"]}
    for event in (promise_event, present_event):
        contract(event, "GameEvent")
    page = play.session.event_page("taeseok", 0, 200)["events"]
    assert any(e.get("payload", {}).get("fulfilledPromiseEventId") for e in page)
    assert not any(
        e.get("payload", {}).get("fulfilledPromiseEventId")
        for e in play.session.event_page("haewon", 0, 200)["events"]
    )


def test_one_promise_is_fulfilled_once(play):
    promised = promise(play)
    first = present(play)
    again = present(play)
    assert play.event(first["eventId"])["payload"]["fulfilledPromiseEventId"] == promised["eventId"]
    assert "fulfilledPromiseEventId" not in play.event(again["eventId"])["payload"]


def test_two_promises_are_fulfilled_in_order(play):
    first = promise(play)
    second = promise(play)
    a = present(play)
    b = present(play)
    assert play.event(a["eventId"])["payload"]["fulfilledPromiseEventId"] == first["eventId"]
    assert play.event(b["eventId"])["payload"]["fulfilledPromiseEventId"] == second["eventId"]


def test_free_text_promise_or_other_evidence_is_not_fulfilment(play):
    promise(play, evidence_id=None)
    shown = present(play)
    assert "fulfilledPromiseEventId" not in play.event(shown["eventId"])["payload"]
    promise(play, evidence_id="E04")
    other = present(play, evidence_id="E01")
    assert "fulfilledPromiseEventId" not in play.event(other["eventId"])["payload"]


def test_presenting_before_promise_does_not_count(play):
    early = present(play)
    promised = promise(play)
    assert "fulfilledPromiseEventId" not in play.event(early["eventId"])["payload"]
    later = present(play)
    assert play.event(later["eventId"])["payload"]["fulfilledPromiseEventId"] == promised["eventId"]


def test_promise_to_other_resident_is_not_fulfilled_here(play):
    promise(play)
    play.go_to("haewon")
    shown = present(play, npc_id="haewon")
    assert "fulfilledPromiseEventId" not in play.event(shown["eventId"])["payload"]


def test_promised_evidence_must_be_presentable(play):
    version = play.session.state_version
    missing = promise(play, evidence_id="E10", expect="rejected")
    assert missing["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"
    assert play.session.state_version == version


@pytest.mark.parametrize(
    "action",
    [
        {"type": "promise", "npcId": "taeseok", "text": "약속", "promisedEvidenceId": 4},
        {"type": "question", "npcId": "taeseok", "text": "질문", "promisedEvidenceId": "E04"},
        {"type": "promise", "npcId": "taeseok", "text": "약속", "evidenceId": "E04"},
    ],
)
def test_invalid_promise_shape_is_rejected(play, action):
    result = play.session.act({"sessionId": SID, "requestId": "bad", "action": action})
    assert result["status"] == "rejected"
    assert result["error"]["code"] == "INVALID_REQUEST"


def test_fulfilment_survives_snapshot(play, case):
    promised = promise(play)
    restored = GameSession.from_snapshot(case, play.session.to_snapshot())
    assert restored._open_promise("taeseok", "E04") == promised["eventId"]
    present(play)
    restored = GameSession.from_snapshot(case, play.session.to_snapshot())
    assert restored._open_promise("taeseok", "E04") is None
