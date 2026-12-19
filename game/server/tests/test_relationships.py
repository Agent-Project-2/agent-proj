"""#13 TodoList 3-14: 수첩의 인물 관계(A 답변 1번 안, 12/12).

- 마을에 알려진 관계는 처음부터 보인다. NPC 내부 관계 수치는 없다.
- 태석이 선우를 보호하려 한 정황은 E03 확보 뒤, 보호 동기는 E03과 태석의 승인된 공식 진술 뒤에 보인다.
- 여진과 선우의 남매 관계는 E09의 `e09-identity` 발췌를 확보한 뒤에만 보인다.
"""

import copy
import json

import pytest
from app.game.case_data import DATA_DIR, CaseDataError, parse_case
from app.game.session import GameSession

SID = "s-relations"
RAW = json.loads((DATA_DIR / "case-01.json").read_text(encoding="utf-8"))


class Play:
    def __init__(self, case):
        self.session = GameSession.new(case, SID)
        self.count = 0

    def act(self, action, responder=None):
        self.count += 1
        request = {"sessionId": SID, "requestId": f"r-{self.count}", "action": action}
        result = self.session.act(request, responder or (lambda context: "그렇군요."))
        assert result["status"] == "accepted", result
        return result

    def relations(self):
        return {item["id"]: item for item in self.session.relationship_views()}

    def facts(self, relationship_id):
        return {fact["id"]: fact for fact in self.relations()[relationship_id]["facts"]}


@pytest.fixture
def play(case):
    return Play(case)


def motive_testimony(context):
    return {
        "sessionId": context["sessionId"],
        "requestId": context["requestId"],
        "npcId": context["npcId"],
        "status": "proposed",
        "basisRefs": [],
        "decision": {"decision": "withhold", "reason": "no_candidate"},
        "statementCandidateId": "taeseok-protection-motive",
    }


def confess(play):
    # #182: 보호 동기 진술은 E04(생존 기록)를 확보한 뒤에만 열린다. 태석은 광장에 머문다.
    play.act({"type": "travel", "locationId": "archive"})
    play.act({"type": "inspect", "objectId": "call"})
    play.act({"type": "travel", "locationId": "square"})
    play.act({"type": "persuade", "npcId": "taeseok", "text": "왜 자백하셨나요?"}, motive_testimony)


def test_known_relationships_show_from_start_without_internal_values(play):
    relations = play.relations()
    assert {item["id"]: (tuple(item["between"]), item["label"]) for item in relations.values()} == {
        "taeseok-seonwoo": (("taeseok", "seonwoo"), "가까운 친구"),
        "yeojin-seonwoo": (("yeojin", "seonwoo"), "독서 친구"),
        "yeojin-haewon": (("yeojin", "haewon"), "가까운 친구"),
        "haewon-seonwoo": (("haewon", "seonwoo"), "카페 주인과 단골"),
    }
    assert all(item["facts"] == [] for item in relations.values())
    assert all(set(item) == {"id", "between", "label", "facts"} for item in relations.values())
    # 공식 경로 밖 사건 원본(공개 조건)은 내보내지 않는다.
    assert "requires" not in str(play.session.relationship_views())


def test_protection_shows_after_e03(play):
    play.act({"type": "travel", "locationId": "office"})
    play.act({"type": "inspect", "objectId": "pass"})
    assert play.facts("taeseok-seonwoo") == {
        "taeseok-shields-seonwoo": {
            "id": "taeseok-shields-seonwoo",
            "title": "선우를 보호하려 함",
            "text": RAW["relationships"][0]["facts"][0]["text"],
            "basisRefs": [{"type": "evidence", "id": "E03"}],
        }
    }


def test_protection_motive_needs_e03_and_approved_statement(play):
    confess(play)
    assert play.session.official_statements(), "태석의 공식 진술이 승인되어야 한다"
    # E03 없이는 보호 정황도 동기도 보이지 않는다(A 답변: E03 확보 이후부터).
    assert play.facts("taeseok-seonwoo") == {}
    play.act({"type": "travel", "locationId": "office"})
    play.act({"type": "inspect", "objectId": "pass"})
    motive = play.facts("taeseok-seonwoo")["taeseok-protection-motive"]
    assert motive["basisRefs"] == [
        {"type": "evidence", "id": "E03"},
        {"type": "statement", "id": "st-taeseok-protection-motive"},
    ]


def test_e03_alone_does_not_show_motive(play):
    play.act({"type": "travel", "locationId": "office"})
    play.act({"type": "inspect", "objectId": "pass"})
    assert "taeseok-protection-motive" not in play.facts("taeseok-seonwoo")


def test_siblings_show_after_official_e09(play):
    play.act({"type": "travel", "locationId": "archive"})
    play.act({"type": "inspect", "objectId": "old-file"})
    play.act({"type": "inspect", "objectId": "death-inquiry"})
    assert play.facts("yeojin-seonwoo") == {}
    play.act({"type": "inspect", "objectId": "protection-inquiry"})
    sibling = play.facts("yeojin-seonwoo")["yeojin-seonwoo-siblings"]
    assert sibling["title"] == "남매"
    assert sibling["basisRefs"] == [{"type": "evidence", "id": "E09"}]


def test_protection_fragment_alone_does_not_show_siblings(case, play):
    """E09를 `e09-protection` 발췌만 확보한 경우(선우의 첫 자발적 제공, PR #152)."""
    play.act({"type": "travel", "locationId": "archive"})
    for object_id in ("old-file", "death-inquiry", "protection-inquiry"):
        play.act({"type": "inspect", "objectId": object_id})
    snapshot = play.session.to_snapshot()
    snapshot["state"]["evidenceFragments"]["E09"] = ["e09-protection"]
    partial = GameSession.from_snapshot(case, snapshot)
    assert {item["id"]: item["facts"] for item in partial.relationship_views()}[
        "yeojin-seonwoo"
    ] == []


def test_relationships_survive_snapshot(case, play):
    play.act({"type": "travel", "locationId": "office"})
    play.act({"type": "inspect", "objectId": "pass"})
    restored = GameSession.from_snapshot(case, play.session.to_snapshot())
    assert restored.relationship_views() == play.session.relationship_views()


@pytest.mark.parametrize(
    "mutate",
    [
        lambda rel: rel[0].update(between=["taeseok", "taeseok"]),
        lambda rel: rel[0].update(between=["taeseok", "nobody"]),
        lambda rel: rel[1].update(between=["seonwoo", "taeseok"]),
        lambda rel: rel[0].update(label=" "),
        lambda rel: rel[0]["facts"][0].update(requires={}),
        lambda rel: rel[0]["facts"][0].update(requires={"evidenceIds": ["E99"]}),
        lambda rel: rel[0]["facts"][0].update(requires={"trust": 3}),
        lambda rel: rel[1]["facts"][0].update(requires={"fragments": {"E09": ["e09-other"]}}),
        lambda rel: rel[0]["facts"][1].update(requires={"statementCandidateIds": ["unknown"]}),
        lambda rel: rel[0]["facts"][1].update(id="taeseok-shields-seonwoo"),
    ],
)
def test_invalid_relationship_data_is_rejected(mutate):
    raw = copy.deepcopy(RAW)
    mutate(raw["relationships"])
    with pytest.raises(CaseDataError):
        parse_case(raw)


def test_official_statement_is_not_listed_twice_in_notebook(play):
    """공식 진술이 된 면담 답변은 수첩에 같은 말이 별개의 근거로 두 번 나오지 않는다."""
    confess(play)
    official = play.session.official_statements()[0]
    records = play.session.notebook_records()
    ids = [record["id"] for record in records if record["kind"] == "statement"]
    assert ids == [f"official.{official['statementId']}"]
    # 공식 진술 기록이 면담 답변의 이벤트 ID를 근거로 이어 두어 이전 근거 참조도 유효하다.
    turn_id = play.session.to_snapshot()["state"]["statements"][0]["turnEventId"]
    assert {"type": "statement", "id": turn_id} in records[-1]["basisRefs"]
