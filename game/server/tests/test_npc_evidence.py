"""NPC의 `get_accessible_evidence` 범위(#14 A 답변 1번 안, 서버·계약 차이 2-4).

NPC는 조사관이 자신에게 제시한 증거와 사건 데이터에서 자신이 `voluntaryHolders`인 자기 자료만 본다.
다른 NPC에게 제시된 자료와 조사관만 확보한 자료는 보이지 않는다. 발췌가 있는 E09는 발췌별 공개 권한
(`knownBy`·`openedByPresentation`)을 따른다.
"""

from itertools import count

import pytest
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

SID = "s-npc-evidence"
# 기록관 공식 조회(protection-inquiry)는 E07과 E06이 있으면 열린다.
TO_E09 = [
    {"type": "travel", "locationId": "archive"},
    {"type": "inspect", "objectId": "old-file"},
    {"type": "inspect", "objectId": "death-inquiry"},
    {"type": "inspect", "objectId": "protection-inquiry"},
]


class Play:
    def __init__(self, case):
        self.session = GameSession.new(case, SID)
        self.ids = count(1)

    def act(self, action):
        request = {"sessionId": SID, "requestId": f"r-{next(self.ids)}", "action": action}
        result = self.session.act(request, lambda context: "봤습니다.")
        assert result["status"] == "accepted", result
        return result

    def present(self, npc_id, evidence_id):
        location = self.session.npc_location(npc_id)
        if self.session.location_id != location:
            self.act({"type": "travel", "locationId": location})
        self.act({"type": "present_evidence", "npcId": npc_id, "evidenceId": evidence_id})

    def lookup(self, npc_id, evidence_id=None, contract=None):
        arguments = {"sessionId": SID}
        if evidence_id is not None:
            arguments["evidenceId"] = evidence_id
        payload = {"name": "get_accessible_evidence", "arguments": arguments}
        result = call_game_tool(self.session, Principal.npc(npc_id), payload)
        if contract is not None:
            contract(payload, "Call", schema="mcp")
            contract(result, "VersionedResult", schema="mcp")
        return result["outcome"]

    def ids_for(self, npc_id):
        return [item["id"] for item in self.lookup(npc_id)["value"]["evidence"]]


@pytest.fixture
def play(case):
    return Play(case)


def test_npc_sees_only_own_materials_at_start(play, contract):
    # 조사관이 처음부터 가진 E01은 어떤 NPC에게도 보이지 않는다.
    assert play.ids_for("haewon") == ["E08", "E15"]
    assert play.ids_for("yeojin") == ["E13"]
    assert play.ids_for("taeseok") == ["E14"]
    assert play.ids_for("seonwoo") == ["E09", "E16"]
    missing = play.lookup("haewon", "E01", contract)
    assert missing["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_own_material_view_matches_case_data(play, case, contract):
    value = play.lookup("haewon", "E08", contract)["value"]
    source = case.evidence["E08"]
    fields = ("title", "source", "eventTime", "detail")
    assert value == {"evidence": [{"id": "E08", **{key: source[key] for key in fields}}]}


def test_presented_evidence_is_visible_only_to_that_npc(play):
    play.act({"type": "travel", "locationId": "archive"})
    play.act({"type": "inspect", "objectId": "call"})
    play.present("taeseok", "E04")
    assert "E04" in play.ids_for("taeseok")
    for other in ("haewon", "yeojin", "seonwoo"):
        assert "E04" not in play.ids_for(other)
        assert play.lookup(other, "E04")["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_e09_fragments_follow_share_rules(play, case):
    for action in TO_E09:
        play.act(action)
    fragments = case.evidence["E09"]["fragments"]
    # 선우는 두 발췌를 모두 안다(자기 자료).
    seonwoo = play.lookup("seonwoo", "E09")["value"]["evidence"][0]
    assert seonwoo["detail"] == case.evidence["E09"]["detail"]

    # 조사관이 두 발췌를 모두 확보했어도, 제시받은 태석에게는 제시로 열리는 생존·인계 발췌만 보인다.
    assert "E09" not in play.ids_for("taeseok")
    play.present("taeseok", "E09")
    taeseok = play.lookup("taeseok", "E09")["value"]["evidence"][0]
    assert taeseok["detail"] == fragments["e09-protection"]

    # 해원은 생존·인계 발췌를 처음부터 알지만 E09 보유자가 아니라 제시받기 전에는 목록에 없다.
    assert "E09" not in play.ids_for("haewon")
    play.present("haewon", "E09")
    haewon = play.lookup("haewon", "E09")["value"]["evidence"][0]
    assert haewon["detail"] == fragments["e09-protection"]


def test_lookup_does_not_change_state_and_survives_snapshot(play, case):
    play.act({"type": "travel", "locationId": "archive"})
    play.act({"type": "inspect", "objectId": "call"})
    play.present("taeseok", "E04")
    version = play.session.state_version
    before = play.ids_for("taeseok")
    assert play.session.state_version == version
    restored = GameSession.from_snapshot(case, play.session.to_snapshot())
    assert restored.npc_evidence_views("taeseok") == play.session.npc_evidence_views("taeseok")
    assert [item["id"] for item in restored.npc_evidence_views("taeseok")] == before
    assert restored.npc_evidence_views("nobody") == []
