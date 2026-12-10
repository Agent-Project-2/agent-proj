"""#82 TodoList 3-23·2-13: 공식 진술 승인과 구조화 면담 응답(#76·#73·#16 합의, #129 계약).

- 면담 문맥에는 그 NPC가 지금 낼 수 있는 후보만 `statementCandidates`로 넘긴다.
- 응답기의 `InterviewResponse`는 일반 답변 `dialogue`, 승인된 공식 진술 `testimony`,
  대체 응답 `notice`로 투영한다. `notice`는 면담 기록·시각·근거를 바꾸지 않는다.
- 면담 밖 공식 진술·정정은 `request_npc_action`의 `publish_statement`·`correct_statement`다.
"""

import copy

import pytest
from app.game.session import GameSession
from app.mcp.game_tools import Principal, call_game_tool

SID = "s-statement"
HAEWON = Principal.npc("haewon")


@pytest.fixture
def session(case):
    """조사관이 해원이 있는 카페에 도착한 세션."""
    session = GameSession.new(case, SID)
    travel = {"type": "travel", "locationId": "cafe"}
    assert session.act({"sessionId": SID, "requestId": "t-1", "action": travel})["status"] == (
        "accepted"
    )
    assert session.npc_location("haewon") == "cafe"
    return session


def ask(session, request_id, reply, action=None):
    """면담 행동을 보내고 응답기가 받은 문맥과 결과를 함께 돌려준다."""
    seen = []

    def responder(context):
        seen.append(copy.deepcopy(context))
        return reply(context) if callable(reply) else reply

    action = action or {"type": "question", "npcId": "haewon", "text": "그날 어디 계셨나요?"}
    result = session.act({"sessionId": SID, "requestId": request_id, "action": action}, responder)
    return result, (seen[0] if seen else None)


def response(context, **fields):
    """계약 InterviewResponse. 식별자는 문맥에서 가져온다."""
    return {
        "sessionId": context["sessionId"],
        "requestId": context["requestId"],
        "npcId": context["npcId"],
        "status": "proposed",
        "basisRefs": [],
        "decision": {"decision": "withhold", "reason": "no_candidate"},
        **fields,
    }


def candidate_ids(context):
    return [item["candidateId"] for item in context["statementCandidates"]]


def test_context_offers_only_available_candidates(session, contract):
    result, context = ask(session, "q-1", lambda c: response(c, utterance="카페에 있었어요."))
    contract(context, "InterviewContext", schema="agent")
    # 정정 후보는 원 진술(부인)이 승인되기 전에는 열리지 않는다. 다른 주민의 후보도 넣지 않는다.
    assert candidate_ids(context) == [
        "haewon-meeting-admission",
        "haewon-push-and-fall",
        "haewon-meeting-denial",
    ]
    assert result["displayKind"] == "dialogue"
    assert "statementId" not in result
    contract(result, "ActionResult")
    assert session.official_statements() == []


def test_responses_used_here_follow_contract(contract):
    context = {"sessionId": SID, "requestId": "q-1", "npcId": "haewon"}
    contract(response(context, utterance="답"), "InterviewResponse", schema="agent")
    contract(
        response(context, statementCandidateId="haewon-push-and-fall"),
        "InterviewResponse",
        schema="agent",
    )


def test_approved_candidate_becomes_testimony_and_statement_record(session, contract):
    version = session.state_version
    result, context = ask(
        session,
        "q-1",
        lambda c: response(
            c, statementCandidateId="haewon-push-and-fall", utterance="제가 밀었어요. 그래서…"
        ),
    )
    contract(result, "ActionResult")
    assert result["displayKind"] == "testimony"
    assert result["statementId"] == "st-haewon-push-and-fall"
    assert result["message"] == "제가 밀었어요. 그래서…"
    # 기준 문구는 title로 함께 보낸다. 화면은 "공식 진술로 기록됨"과 함께 보여 준다.
    assert result["title"].startswith("윤해원은 구 사무소에서 상대를 밀쳤고")
    assert session.state_version == version + 1

    [record] = session.official_statements()
    contract(record, "StatementRecord")
    assert record["text"] == result["title"]
    assert record["utterance"] == "제가 밀었어요. 그래서…"
    assert record["correctsStatementId"] is None

    # 서버 이벤트: 발화자(와 같은 장소 NPC)만 본다. 조사관 면담 이벤트가 원인이다.
    [event] = [
        e
        for e in session.event_page("haewon", 0, 200)["events"]
        if e["type"] == "statement_published"
    ]
    contract(event, "GameEvent")
    assert event["payload"] == record and event["eventId"] == record["eventId"]
    assert event["causationEventId"] == result["eventId"]
    assert event["actorId"] == "haewon"
    assert not [
        e
        for e in session.event_page("taeseok", 0, 200)["events"]
        if e["type"] == "statement_published"
    ]

    # 수첩에는 기준 문구로 남고, 공식 진술 ID와 면담 답변 둘 다 근거로 고를 수 있다.
    official = next(r for r in session.notebook_records() if r["id"].startswith("official."))
    contract(official, "NotebookRecord")
    assert official["summary"] == record["text"]
    assert official["basisRefs"][:2] == [
        {"type": "statement", "id": "st-haewon-push-and-fall"},
        {"type": "statement", "id": result["eventId"]},
    ]
    assert ("statement", "st-haewon-push-and-fall") in session._owned_basis()

    # 승인된 후보와, 함께 성립할 수 없는 부인 후보는 다음 문맥에서 빠진다.
    _, context = ask(session, "q-2", lambda c: response(c, utterance="더는 할 말이 없어요."))
    assert candidate_ids(context) == ["haewon-meeting-admission"]


def test_statement_without_utterance_uses_canonical_text(session):
    result, _ = ask(
        session, "q-1", lambda c: response(c, statementCandidateId="haewon-meeting-admission")
    )
    assert result["displayKind"] == "testimony"
    assert result["message"] == result["title"]
    [record] = session.official_statements()
    assert "utterance" not in record
    assert session.public_state()["interviews"]["haewon"][0]["text"] == record["text"]


@pytest.mark.parametrize(
    ("candidate_id", "utterance"),
    [
        # 다른 주민의 후보: 공개되면 안 되는 표현이 대사로 와도 화면·기록에 남기지 않는다.
        ("taeseok-protection-motive", "주민을 감싸려고 숨겼어요."),
        ("taeseok-protection-motive", None),
        # 아직 열리지 않은 자기 후보
        ("haewon-meeting-correction", "사실 약속 장소에 갔어요."),
        ("haewon-meeting-correction", None),
    ],
)
def test_rejected_proposal_is_notice_without_state_change(session, candidate_id, utterance):
    # 승인하지 못한 제안은 대사 유무와 관계없이 서버 안내(notice)만 보이고 상태를 바꾸지 않는다.
    extra = {} if utterance is None else {"utterance": utterance}
    before = session.to_snapshot()
    result, _ = ask(
        session, "q-1", lambda c: response(c, statementCandidateId=candidate_id, **extra)
    )
    assert result["displayKind"] == "notice"
    assert "eventId" not in result and "statementId" not in result
    assert result["message"] == "윤해원이 답을 고르다 말을 멈췄습니다. 다시 물어봐 주세요."
    if utterance is not None:
        assert utterance not in result["message"]
    assert session.official_statements() == []
    after = session.to_snapshot()
    after["state"]["receipts"]["investigator"].pop("q-1")
    assert after == before


def test_fallback_is_notice_without_state_change(session, contract):
    before = session.to_snapshot()
    result, _ = ask(
        session,
        "q-1",
        lambda c: response(
            c,
            status="fallback",
            utterance="잠시 생각을 정리할게요.",
            decision={"decision": "withhold", "reason": "unavailable"},
        ),
    )
    contract(result, "ActionResult")
    assert result == {
        "status": "accepted",
        "requestId": "q-1",
        "message": "잠시 생각을 정리할게요.",
        "displayKind": "notice",
    }
    after = session.to_snapshot()
    # 요청 기록만 남는다(같은 ID 재전송은 같은 안내를 재생). 시각·면담·진술·버전은 그대로다.
    after["state"]["receipts"]["investigator"].pop("q-1")
    assert after == before


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(npcId="taeseok"),
        lambda r: r.update(requestId="other"),
        lambda r: r.update(status="done"),
        lambda r: r.update(extra=1),
        lambda r: r.pop("decision"),
        lambda r: r.pop("utterance"),
        lambda r: r.update(statementCandidateId="haewon-push-and-fall", utterance="말" * 501),
        lambda r: r.update(statementCandidateId="haewon-push-and-fall", utterance=None),
        lambda r: r.update(utterance=None),
        lambda r: r.update(statementCandidateId="haewon-push-and-fall", status="fallback"),
    ],
)
def test_invalid_interview_response_is_response_unavailable(session, mutate):
    def reply(context):
        value = response(context, utterance="답")
        mutate(value)
        return value

    before = session.to_snapshot()
    result, _ = ask(session, "q-1", reply)
    assert result["status"] == "failed"
    assert result["error"]["code"] == "RESPONSE_UNAVAILABLE"
    assert result["application"] == "not_sent"
    assert session.to_snapshot() == before


def publish(session, request_id, action, principal=HAEWON, contract=None, causation=None):
    """NPC 행동 요청. 원인 이벤트를 생략하면 그 NPC가 본 마지막 서버 이벤트다."""
    causation = causation or session.event_page(principal.npc_id, 0, 200)["events"][-1]["eventId"]
    call = {
        "name": "request_npc_action",
        "arguments": {
            "sessionId": SID,
            "requestId": request_id,
            "causationEventId": causation,
            "action": action,
        },
    }
    if contract is not None:
        contract(call, "Call", schema="mcp")
    return call_game_tool(session, principal, call)["outcome"]


def test_npc_publish_and_correct_statement(session, contract):
    denial = {"type": "publish_statement", "statementCandidateId": "haewon-meeting-denial"}
    spoken = {**denial, "utterance": "그 약속에는 안 갔어요."}
    cause = session.event_page("haewon", 0, 200)["events"][-1]["eventId"]
    outcome = publish(session, "n-1", spoken, contract=contract, causation=cause)
    assert outcome["value"]["status"] == "accepted"
    assert publish(session, "n-1", spoken, causation=cause)["value"]["replayed"]
    [record] = session.official_statements()
    assert record["statementId"] == "st-haewon-meeting-denial"
    public = session.public_state()
    assert public["events"][-1]["type"] == "statement_published"
    contract(public, "PublicSession")

    # 만남 인정은 부인과 함께 성립하지 않는다. 번복은 정정 후보로만 할 수 있다.
    admission = {"type": "publish_statement", "statementCandidateId": "haewon-meeting-admission"}
    assert publish(session, "n-2", admission)["value"]["error"]["code"] == "UNAVAILABLE"
    correction = "haewon-meeting-correction"
    wrong = {"type": "correct_statement", "statementId": "st-x", "statementCandidateId": correction}
    assert publish(session, "n-3", wrong)["value"]["error"]["code"] == "UNAVAILABLE"
    as_publish = {"type": "publish_statement", "statementCandidateId": correction}
    assert publish(session, "n-4", as_publish)["value"]["error"]["code"] == "UNAVAILABLE"

    correct = {**wrong, "statementId": record["statementId"]}
    assert publish(session, "n-5", correct, contract=contract)["value"]["status"] == "accepted"
    first, second = session.official_statements()
    contract(second, "StatementRecord")
    assert second["correctsStatementId"] == first["statementId"]
    assert {"type": "statement", "id": first["statementId"]} in second["basisRefs"]
    # 정정 사슬은 마지막 승인 진술만 판정에 쓴다. 원 기록은 남는다.
    assert session.latest_statement_candidates() == {second["statementId"]: correction}


def test_npc_statement_requires_investigator_at_same_place(session):
    travel = {"type": "travel", "locationId": "square"}
    assert session.act({"sessionId": SID, "requestId": "t-2", "action": travel})["status"] == (
        "accepted"
    )
    action = {"type": "publish_statement", "statementCandidateId": "haewon-push-and-fall"}
    assert publish(session, "n-1", action)["value"]["error"]["code"] == "NOT_HERE"
    # 다른 주민의 후보는 위치보다 먼저 UNAVAILABLE이다.
    other = {"type": "publish_statement", "statementCandidateId": "taeseok-protection-motive"}
    assert publish(session, "n-2", other)["value"]["error"]["code"] == "UNAVAILABLE"
    assert session.official_statements() == []


@pytest.mark.parametrize("action_type", ["publish_statement", "correct_statement"])
@pytest.mark.parametrize("utterance", ["", " 앞 공백", "말" * 501, 3, None])
def test_npc_statement_utterance_format(session, action_type, utterance):
    # 명시적인 null도 생략과 구분해 형식 오류로 거절한다(#133 리뷰).
    action = {
        "type": action_type,
        "statementCandidateId": "haewon-push-and-fall",
        "utterance": utterance,
    }
    if action_type == "correct_statement":
        action["statementId"] = "stmt-1"
    before = session.to_snapshot()
    assert publish(session, "n-1", action)["error"]["code"] == "INVALID_REQUEST"
    assert session.to_snapshot() == before


def test_statements_survive_snapshot_and_old_snapshot_loads(session, case):
    ask(session, "q-1", lambda c: response(c, statementCandidateId="haewon-push-and-fall"))
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert restored.official_statements() == session.official_statements()

    old = session.to_snapshot()
    del old["state"]["statements"]
    assert GameSession.from_snapshot(case, old).official_statements() == []
