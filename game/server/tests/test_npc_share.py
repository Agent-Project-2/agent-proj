"""#82 NPC 정보 전달 호스트 함수와 NPC 도구 등록 경계(초안).

A의 agent 패키지는 import하지 않는다. NpcTools와의 실제 연결은 scripts/check_npc_tools_bridge.py에서
확인한다. 여기서는 처리 순서·중복 판별·실행 조건·이벤트 형식과 MCP 등록 경계를 대역 처리기로 본다.
"""

import asyncio
import json

import pytest
from app.game.npc_share import (
    npc_events,
    npc_events_after,
    request_share,
    same_location,
    share_candidates,
)
from app.game.session import GameSession
from app.game.store import SessionStore
from app.mcp.game_tools import Principal
from app.mcp.npc_registration import NPC_TOOL_NAMES, call_npc_tool
from app.mcp.server import CONTRACT_SCHEMA, GRANT_META_KEY, Grant, create_server
from mcp import Client

SESSION_ID = "share-session"
CAUSE = "ev-1"
CANDIDATE = {
    "recipientNpcId": "jaehyeon",
    "fragmentId": "e04-time-contradiction",
    "sourceRef": {"type": "evidence", "id": "E04"},
}
SUMMARY = "도현의 자백 시각과 통화 기록의 시각이 맞지 않는다."
CLOCK = "2026-12-01T00:00:00.000Z"


def fragments(session, sender, cause_id):
    if sender == "harin" and cause_id == CAUSE:
        return [{"candidate": dict(CANDIDATE), "summary": SUMMARY}]
    return []


def args(request_id="r-share-1", **overrides):
    return {
        "sessionId": SESSION_ID,
        "requestId": request_id,
        "causationEventId": CAUSE,
        "candidate": json.loads(json.dumps(CANDIDATE)),
        **overrides,
    }


class Counter:
    def __init__(self, answer=True):
        self.answer = answer
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return self.answer


@pytest.fixture
def session(case):
    return GameSession.new(case, SESSION_ID)


def share(session, arguments, may_share, reachable=lambda *_: True):
    return request_share(
        session,
        "harin",
        arguments,
        may_share,
        fragments=fragments,
        reachable=reachable,
        clock=lambda: CLOCK,
    )


def test_candidates_come_only_from_injected_fragments(session):
    assert share_candidates(session, "harin", CAUSE) == []
    assert share_candidates(session, "harin", CAUSE, fragments) == [CANDIDATE]
    assert share_candidates(session, "harin", "ev-missing", fragments) == []
    assert share_candidates(session, "nobody", CAUSE, fragments) == []


def test_case_01_residents_are_never_together_by_default(session):
    # 기본 실행 조건(같은 장소)으로는 case-01에서 승인되는 전달이 없다. A와 정할 사항이다.
    assert not same_location(session, "harin", "jaehyeon")
    receipt = share(session, args(), Counter(), reachable=same_location)
    assert receipt["status"] == "rejected"
    assert receipt["error"]["code"] == "NOT_HERE"
    assert npc_events(session) == []


def test_accepted_share_records_private_event_and_receipt(session, contract):
    version = session.state_version
    public_events = session.public_state()["events"]
    may = Counter()
    receipt = share(session, args(), may)
    assert receipt == {
        "status": "accepted",
        "requestId": "r-share-1",
        "eventId": "ev-share-1",
        "replayed": False,
    }
    contract(receipt, "WriteReceipt", "mcp")
    [event] = npc_events(session)
    contract(event, "SharedInformationEvent")
    assert event["payload"]["visibility"] == {"kind": "npc", "npcIds": ["jaehyeon"]}
    assert event["payload"]["summary"] == SUMMARY
    assert event["recordedAt"] == CLOCK
    # 조사관 공개 상태에는 드러나지 않는다.
    assert session.state_version == version
    assert session.public_state()["events"] == public_events
    assert npc_events_after(session, 1) == []
    assert may.calls == 1


def test_replay_skips_may_share_and_conflict_is_rejected(session):
    share(session, args(), Counter())
    exhausted = Counter(answer=False)
    replay = share(session, args(), exhausted)
    assert replay["status"] == "accepted" and replay["replayed"] is True
    assert exhausted.calls == 0
    conflict = share(session, args(expectedStateVersion=0), exhausted)
    assert conflict["error"]["code"] == "REQUEST_CONFLICT"
    assert len(npc_events(session)) == 1


def test_rejections_are_recorded_after_ledger_and_form_errors_are_not(session):
    denied = share(session, args("r-deny"), Counter(answer=False))
    assert denied["error"]["code"] == "FORBIDDEN"
    again = share(session, args("r-deny"), Counter())
    assert again == denied

    stale = share(session, args("r-stale", expectedStateVersion=999), Counter())
    assert stale["error"]["code"] == "STALE_STATE"

    # 서버 발췌에 없는 후보는 may_share가 참이어도 거절한다.
    other = {**CANDIDATE, "fragmentId": "made-up"}
    assert share(session, args("r-fake", candidate=other), Counter())["error"]["code"] == (
        "FORBIDDEN"
    )

    for arguments, code in [
        (args("r-bad", sessionId="other-session"), "SESSION_MISMATCH"),
        (args("r-bad", causationEventId="ev-missing"), "INVALID_REQUEST"),
        (args("r-bad", candidate={**CANDIDATE, "recipientNpcId": "harin"}), "INVALID_REQUEST"),
        (args("r-bad", candidate={**CANDIDATE, "recipientNpcId": "ghost"}), "INVALID_REQUEST"),
        (args("r-bad", expectedStateVersion=True), "INVALID_REQUEST"),
        (args("r-bad", extra="x"), "INVALID_REQUEST"),
    ]:
        may = Counter()
        assert share(session, arguments, may)["error"]["code"] == code
        assert may.calls == 0
    # 형식·세션·원인 오류는 기록하지 않으므로 같은 ID로 올바르게 다시 보낼 수 있다.
    assert share(session, args("r-bad"), Counter())["status"] == "accepted"


def test_may_share_exception_leaves_no_record(session):
    def broken():
        raise RuntimeError("npc state unavailable")

    with pytest.raises(RuntimeError):
        share(session, args(), broken)
    assert npc_events(session) == []
    assert share(session, args(), Counter())["status"] == "accepted"


def test_share_state_survives_snapshot(case, session):
    share(session, args(), Counter())
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert npc_events(restored) == npc_events(session)
    replay = share(restored, args(), Counter(answer=False))
    assert replay["replayed"] is True


def test_call_npc_tool_forbids_without_handler_or_for_investigator(session):
    call = {"name": "get_npc_memory", "arguments": {"sessionId": SESSION_ID, "npcId": "harin"}}
    calls = []

    def handler(principal, game_session, tool_call):
        calls.append(principal)
        return {"name": tool_call["name"], "outcome": {"kind": "ok", "value": {"memories": []}}}

    for handler_, principal in [
        (None, Principal.npc("harin")),
        (handler, Principal.investigator()),
        (handler, Principal.npc("ghost")),
    ]:
        result = call_npc_tool(handler_, session, principal, call)
        assert result["outcome"]["error"]["code"] == "FORBIDDEN"
    assert calls == []
    assert call_npc_tool(handler, session, Principal.npc("harin"), call)["outcome"]["kind"] == "ok"

    with pytest.raises(TypeError):
        call_npc_tool(lambda *_: {"name": "other"}, session, Principal.npc("harin"), call)


def run_server(tmp_path, case, handler, script):
    store = SessionStore(tmp_path / "game.sqlite3")
    store.save(GameSession.new(case, SESSION_ID))
    grants = {
        "tok-investigator": Grant(SESSION_ID, Principal.investigator()),
        "tok-npc-harin": Grant(SESSION_ID, Principal.npc("harin")),
    }
    server = create_server(store, grants, case=case, npc_tool_handler=handler)

    async def main():
        async with Client(server) as client:
            return await script(client)

    try:
        return asyncio.run(main()), store.load(case, SESSION_ID)
    finally:
        store.close()


def test_mcp_lists_npc_tools_only_with_handler(tmp_path, case):
    async def names(client):
        return {tool.name: tool for tool in (await client.list_tools()).tools}

    without, _ = run_server(tmp_path / "a", case, None, names)
    assert not NPC_TOOL_NAMES & set(without)
    with_handler, _ = run_server(tmp_path / "b", case, lambda *_: None, names)
    assert NPC_TOOL_NAMES <= set(with_handler)
    send = with_handler["send_message"].input_schema
    assert "$ref" not in json.dumps(send)
    assert send["properties"]["candidate"]["required"] == [
        "recipientNpcId",
        "fragmentId",
        "sourceRef",
    ]
    assert CONTRACT_SCHEMA.exists()


def test_mcp_routes_npc_principal_to_handler_and_saves_share(tmp_path, case):
    seen = []

    def handler(principal, game_session, call):
        seen.append((principal, game_session.session_id, call["name"]))
        receipt = request_share(
            game_session,
            principal.npc_id,
            call["arguments"],
            lambda: True,
            fragments=fragments,
            reachable=lambda *_: True,
            clock=lambda: CLOCK,
        )
        return {"name": call["name"], "outcome": {"kind": "ok", "value": receipt}}

    async def script(client):
        results = []
        for token in ("tok-investigator", "tok-npc-harin"):
            result = await client.call_tool("send_message", args(), meta={GRANT_META_KEY: token})
            results.append((result.is_error, result.structured_content))
        return results

    (forbidden, accepted), stored = run_server(tmp_path, case, handler, script)
    assert forbidden == (
        True,
        {"code": "FORBIDDEN", "message": "이 도구를 사용할 권한이 없습니다."},
    )
    assert accepted[0] is False and accepted[1]["status"] == "accepted"
    assert seen == [(Principal.npc("harin"), SESSION_ID, "send_message")]
    assert [event["eventId"] for event in npc_events(stored)] == ["ev-share-1"]
