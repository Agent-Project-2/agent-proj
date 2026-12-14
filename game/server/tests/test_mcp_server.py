"""#12 실제 MCP 서버(TodoList 3-8~3-12).

공식 MCP SDK 클라이언트로 `python -m app.mcp.server`를 stdio 하위 프로세스로 띄워 실제 프로토콜
(initialize → tools/list → tools/call)로 호출한다. 결과는 공통 계약 스키마로 확인하고, 같은 SQLite
파일을 쓰는 HTTP 서버와 상태가 이어지는지도 본다.
"""

import asyncio
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from app.api.routes import COOKIE_NAME
from app.game.session import GameSession
from app.game.store import SessionStore
from app.main import create_app
from app.mcp.server import GRANT_META_KEY, GRANTS_ENV, GrantError, contract_tools, parse_grants
from fastapi.testclient import TestClient
from mcp import ClientSession, MCPError, StdioServerParameters, stdio_client

SERVER_DIR = Path(__file__).resolve().parents[1]
SESSION_ID = "mcp-session"
TOKENS = {
    "investigator": "tok-investigator-0001",
    "haewon": "tok-npc-haewon-0001",
    "other": "tok-other-session-0001",
}
GRANTS = {
    TOKENS["investigator"]: {"sessionId": SESSION_ID, "role": "investigator"},
    TOKENS["haewon"]: {"sessionId": SESSION_ID, "role": "npc", "npcId": "haewon"},
    TOKENS["other"]: {"sessionId": "missing-session", "role": "investigator"},
}


@pytest.fixture
def db_path(tmp_path, case):
    """E01·E02·E03을 확보하고 기록관에 선 조사관 세션을 미리 저장한다."""
    path = tmp_path / "game.sqlite3"
    store = SessionStore(path)
    session = GameSession.new(case, SESSION_ID)
    steps = [
        {"type": "travel", "locationId": "office"},
        {"type": "inspect", "objectId": "scene-report"},
        {"type": "inspect", "objectId": "pass"},
        {"type": "travel", "locationId": "archive"},
    ]
    for index, action in enumerate(steps):
        payload = {"sessionId": SESSION_ID, "requestId": f"setup-{index}", "action": action}
        assert session.act(payload)["status"] == "accepted"
    store.save(session)
    store.close()
    return path


def unwrap(name, result):
    """#78 봉투 규칙(A의 게임 MCP 클라이언트와 같은 확인)을 점검하고 결과 값·오류를 꺼낸다."""
    envelope = result.structured_content
    assert envelope["contractVersion"] == 1
    assert envelope["name"] == name
    assert json.loads(result.content[0].text) == envelope
    outcome = envelope["outcome"]
    if outcome["kind"] == "error":
        assert result.is_error is True
        return outcome["error"]
    assert result.is_error is (outcome["value"].get("status") in ("rejected", "failed"))
    return outcome["value"]


def run_client(db_path, script, *, mock_responder=True):
    """MCP 서버 프로세스를 띄우고 script(session, call)을 실행한 결과를 돌려준다."""
    env = {
        **os.environ,
        GRANTS_ENV: json.dumps(GRANTS),
        "GAME_DB_PATH": str(db_path),
        "GAME_MOCK_RESPONDER": "1" if mock_responder else "0",
    }
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "app.mcp.server"], cwd=SERVER_DIR, env=env
    )

    async def main():
        async with stdio_client(parameters) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=10.0) as session:
                await session.initialize()

                async def call(name, arguments, who="investigator"):
                    meta = {GRANT_META_KEY: TOKENS[who]} if who else None
                    result = await session.call_tool(name, arguments, meta=meta)
                    return result.is_error, unwrap(name, result)

                return await script(session, call)

    return asyncio.run(main())


def stored(case, db_path):
    store = SessionStore(db_path)
    try:
        return store.load(case, SESSION_ID)
    finally:
        store.close()


def test_tools_list_matches_contract_arguments(db_path):
    async def script(session, call):
        return (await session.list_tools()).tools

    tools = {tool.name: tool for tool in run_client(db_path, script)}
    assert set(tools) == {
        "get_world_state",
        "get_accessible_evidence",
        "present_evidence",
        "get_investigation_records",
        "add_investigation_record",
        "get_action_result",
        "request_npc_action",
    }
    expected = {tool.name: tool.input_schema for tool in contract_tools()}
    assert {name: tool.input_schema for name, tool in tools.items()} == expected


def test_investigator_reads_world_and_evidence_over_mcp(db_path, contract):
    async def script(session, call):
        return [
            await call("get_world_state", {"sessionId": SESSION_ID}),
            await call("get_accessible_evidence", {"sessionId": SESSION_ID}),
            await call("get_accessible_evidence", {"sessionId": SESSION_ID, "evidenceId": "E09"}),
        ]

    world, evidence, hidden = run_client(db_path, script)
    assert world[0] is False
    contract(world[1], "WorldState")
    assert world[1]["locationId"] == "archive"
    assert evidence[0] is False
    assert [item["id"] for item in evidence[1]["evidence"]] == ["E01", "E02", "E03"]
    assert "acquired" not in evidence[1]["evidence"][0]
    # 미획득 증거는 업무 거절이며 제목·내용을 드러내지 않는다.
    assert hidden[0] is True
    assert hidden[1]["code"] == "EVIDENCE_NOT_ACQUIRED"
    assert "출생" not in json.dumps(hidden[1], ensure_ascii=False)


def test_record_tool_writes_once_and_http_sees_it(db_path, case, contract):
    before = stored(case, db_path).state_version
    pass_inspected = stored(case, db_path).public_state()["events"][3]["eventId"]
    arguments = {
        "sessionId": SESSION_ID,
        "requestId": "mcp-note-1",
        "causationEventId": pass_inspected,
        "record": {
            "kind": "link",
            "summary": "출입증과 조사표는 같은 현장에서 나왔다.",
            "basisRefs": [{"type": "evidence", "id": "E02"}, {"type": "evidence", "id": "E03"}],
        },
    }

    async def script(session, call):
        first = await call("add_investigation_record", arguments)
        again = await call("add_investigation_record", arguments)
        listed = await call("get_investigation_records", {"sessionId": SESSION_ID})
        return first, again, listed

    first, again, listed = run_client(db_path, script)
    assert first[0] is False
    contract(first[1], "WriteReceipt", schema="mcp")
    assert first[1] == {
        "status": "accepted",
        "requestId": "mcp-note-1",
        "eventId": "note-1",
        "replayed": False,
    }
    assert again[1]["replayed"] is True
    assert [r["id"] for r in listed[1]["records"]].count("note-1") == 1
    for record in listed[1]["records"]:
        contract(record, "NotebookRecord")

    # 같은 파일을 쓰는 HTTP 서버에서 MCP 기록이 보이고, 상태 버전은 한 번만 올랐다.
    assert stored(case, db_path).state_version == before + 1
    with TestClient(create_app(db_path)) as client:
        client.cookies.set(COOKIE_NAME, SESSION_ID)
        ids = [r["id"] for r in client.get("/api/notebook").json()["records"]]
    assert "note-1" in ids


def test_present_evidence_applies_with_responder(db_path, case, contract):
    async def script(session, call):
        return await call(
            "present_evidence",
            {
                "sessionId": SESSION_ID,
                "requestId": "mcp-present",
                "npcId": "yeojin",
                "evidenceId": "E02",
            },
        )

    is_error, value = run_client(db_path, script)
    assert is_error is False
    contract(value, "VersionedActionResult")
    assert value["status"] == "accepted"
    assert value["message"].startswith("[Mock 응답]")
    assert value["displayKind"] == "dialogue"
    assert (
        stored(case, db_path).public_state()["interviews"]["yeojin"][0]["presentedEvidenceId"]
        == "E02"
    )


def test_structured_content_is_versioned_envelope(db_path, contract):
    """#78 확정 계약: structuredContent는 {contractVersion, name, outcome} 봉투 전체다.

    정상 값·규칙상 거절·도구 오류·전송 단계 거절(토큰 없음) 모두 `VersionedResult`를 통과해야
    A의 게임 MCP 클라이언트(`agent/app/mcp/game_client.py`)가 결과를 받아들인다.
    """
    present = {"sessionId": SESSION_ID, "npcId": "yeojin"}

    async def script(session, call):
        calls = {
            "ok": ("get_world_state", {"sessionId": SESSION_ID}, TOKENS["investigator"]),
            "accepted": (
                "present_evidence",
                {**present, "requestId": "env-ok", "evidenceId": "E02"},
                TOKENS["investigator"],
            ),
            "rejected": (
                "present_evidence",
                {**present, "requestId": "env-no", "evidenceId": "E09"},
                TOKENS["investigator"],
            ),
            "tool_error": (
                "get_investigation_records",
                {"sessionId": SESSION_ID},
                TOKENS["haewon"],
            ),
            "no_grant": ("get_world_state", {"sessionId": SESSION_ID}, None),
        }
        results = {}
        for key, (name, arguments, token) in calls.items():
            meta = {GRANT_META_KEY: token} if token else None
            result = await session.call_tool(name, arguments, meta=meta)
            results[key] = (name, result.is_error, result.structured_content)
        return results

    results = run_client(db_path, script)
    for name, _, envelope in results.values():
        contract(envelope, "VersionedResult", schema="mcp")
        assert envelope["contractVersion"] == 1 and envelope["name"] == name
    assert results["ok"][1] is False and results["accepted"][1] is False
    assert results["accepted"][2]["outcome"]["value"]["displayKind"] == "dialogue"
    assert results["rejected"][1] is True
    assert results["tool_error"][2]["outcome"]["error"]["code"] == "FORBIDDEN"
    assert results["no_grant"][1] is True
    assert results["no_grant"][2]["outcome"]["error"]["code"] == "FORBIDDEN"


def test_npc_move_over_mcp_is_saved_and_replayed(db_path, case, contract):
    """#82 3-23: NPC grant로 이동을 요청하면 저장되고, 같은 요청은 재생되며, 조사관은 요청할 수 없다."""
    # 조사관이 해원의 카페로 가면 해원이 그 도착을 본다. 해원은 그 이벤트를 원인으로 이동을 요청한다.
    store = SessionStore(db_path)
    try:
        before = store.load(case, SESSION_ID)
        travel = {"type": "travel", "locationId": "cafe"}
        before.act({"sessionId": SESSION_ID, "requestId": "to-cafe", "action": travel})
        store.save(before)
    finally:
        store.close()
    causation = before.event_page("haewon", 0, 200)["events"][-1]["eventId"]
    arguments = {
        "sessionId": SESSION_ID,
        "requestId": "npc-move-1",
        "causationEventId": causation,
        "action": {"type": "move", "locationId": "archive"},
    }

    async def script(session, call):
        return {
            "move": await call("request_npc_action", arguments, "haewon"),
            "again": await call("request_npc_action", arguments, "haewon"),
            "investigator": await call("request_npc_action", arguments),
            "lookup": await call(
                "get_action_result",
                {"sessionId": SESSION_ID, "requestId": "npc-move-1"},
                "haewon",
            ),
        }

    results = run_client(db_path, script)
    is_error, receipt = results["move"]
    assert is_error is False
    contract(receipt, "WriteReceipt", schema="mcp")
    assert receipt["status"] == "accepted" and receipt["replayed"] is False
    assert results["again"] == (False, {**receipt, "replayed": True})
    assert results["investigator"] == (
        True,
        {"code": "FORBIDDEN", "message": "이 도구를 사용할 권한이 없습니다."},
    )
    assert results["lookup"][1]["receipt"]["eventId"] == receipt["eventId"]
    after = stored(case, db_path)
    assert after.npc_location("haewon") == "archive"
    assert after.state_version == before.state_version + 1


def test_responder_failure_is_error_and_not_saved(db_path, case):
    before = stored(case, db_path).to_snapshot()

    async def script(session, call):
        return await call(
            "present_evidence",
            {
                "sessionId": SESSION_ID,
                "requestId": "mcp-fail",
                "npcId": "yeojin",
                "evidenceId": "E02",
            },
        )

    is_error, value = run_client(db_path, script, mock_responder=False)
    assert is_error is True
    assert value["status"] == "failed"
    assert value["error"]["code"] == "RESPONSE_UNAVAILABLE"
    assert stored(case, db_path).to_snapshot() == before


def test_rule_rejection_is_error_result(db_path):
    async def script(session, call):
        return await call(
            "present_evidence",
            {
                "sessionId": SESSION_ID,
                "requestId": "mcp-unowned",
                "npcId": "yeojin",
                "evidenceId": "E09",
            },
        )

    is_error, value = run_client(db_path, script)
    assert is_error is True
    assert value["status"] == "rejected"
    assert value["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_permissions_and_session_are_checked_without_leaks(db_path, case):
    before = stored(case, db_path).to_snapshot()

    async def script(session, call):
        return {
            "npc_notebook": await call(
                "get_investigation_records", {"sessionId": SESSION_ID}, "haewon"
            ),
            "npc_present": await call(
                "present_evidence",
                {"sessionId": SESSION_ID, "requestId": "x", "npcId": "yeojin", "evidenceId": "E01"},
                "haewon",
            ),
            "npc_evidence": await call(
                "get_accessible_evidence", {"sessionId": SESSION_ID}, "haewon"
            ),
            "npc_world": await call("get_world_state", {"sessionId": SESSION_ID}, "haewon"),
            "no_grant": await call("get_world_state", {"sessionId": SESSION_ID}, None),
            "other_session_arg": await call("get_world_state", {"sessionId": "someone-else"}),
            "grant_without_session": await call(
                "get_world_state", {"sessionId": "missing-session"}, "other"
            ),
            "bad_args": await call("get_world_state", {"sessionId": SESSION_ID, "extra": "1"}),
        }

    results = run_client(db_path, script)
    codes = {name: value.get("code") for name, (_, value) in results.items()}
    assert codes["npc_notebook"] == "FORBIDDEN"
    assert codes["npc_present"] == "FORBIDDEN"
    assert codes["no_grant"] == "FORBIDDEN"
    assert codes["other_session_arg"] == "SESSION_MISMATCH"
    assert codes["grant_without_session"] == "SESSION_MISMATCH"
    assert codes["bad_args"] == "INVALID_REQUEST"
    assert all(results[name][0] for name in codes if codes[name])
    # NPC는 제시받은 자료와 자기 자료만 보고(#14 1번 안), 자기 위치와 자신만 본다.
    assert [item["id"] for item in results["npc_evidence"][1]["evidence"]] == ["E08", "E15"]
    assert results["npc_world"][1]["residentIds"] == ["haewon"]
    assert stored(case, db_path).to_snapshot() == before


def test_unknown_tool_is_protocol_error(db_path):
    async def script(session, call):
        try:
            await call("delete_case", {"sessionId": SESSION_ID})
        except MCPError as exc:
            return exc.message
        return None

    assert run_client(db_path, script) == "unknown_tool"


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "{}",
        json.dumps({"short": {"sessionId": "s", "role": "investigator"}}),
        json.dumps({"long-enough": {"sessionId": "bad id", "role": "investigator"}}),
        json.dumps({"long-enough": {"sessionId": "s", "role": "npc"}}),
        json.dumps({"long-enough": {"sessionId": "s", "role": "admin"}}),
        json.dumps({"long-enough": {"sessionId": "s", "role": "investigator", "npcId": "haewon"}}),
    ],
)
def test_invalid_grants_are_refused(raw):
    with pytest.raises(GrantError):
        parse_grants(raw)


def test_server_refuses_to_start_without_grants(db_path):
    env = {**os.environ, "GAME_DB_PATH": str(db_path)}
    env.pop(GRANTS_ENV, None)
    done = subprocess.run(
        [sys.executable, "-m", "app.mcp.server"],
        cwd=SERVER_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode != 0
    assert GRANTS_ENV in done.stderr


def test_exclusive_transaction_rolls_back_on_error(db_path, case):
    """도구 처리 중 예외가 나면 저장하지 않는다. 다른 프로세스의 갱신도 덮어쓰지 않는다."""
    store = SessionStore(db_path)
    before = store.load(case, SESSION_ID).to_snapshot()
    with pytest.raises(RuntimeError), store.exclusive():
        session = store.load(case, SESSION_ID)
        session.act(
            {
                "sessionId": SESSION_ID,
                "requestId": "rollback",
                "action": {"type": "travel", "locationId": "cafe"},
            }
        )
        store.save(session)
        raise RuntimeError("처리 중 장애")
    assert store.load(case, SESSION_ID).to_snapshot() == before
    store.close()


def test_exclusive_transaction_recovers_after_commit_failure(db_path, case):
    """다른 연결의 읽기 잠금으로 커밋이 실패하면 롤백하고, 잠금이 풀린 뒤 다음 요청은 정상 처리한다."""
    store = SessionStore(db_path)
    store._db.execute("PRAGMA busy_timeout = 50")
    before = store.load(case, SESSION_ID).to_snapshot()

    def travel(request_id, location_id):
        session = store.load(case, SESSION_ID)
        payload = {
            "sessionId": SESSION_ID,
            "requestId": request_id,
            "action": {"type": "travel", "locationId": location_id},
        }
        assert session.act(payload)["status"] == "accepted"
        store.save(session)

    reader = sqlite3.connect(db_path, isolation_level=None)
    reader.execute("BEGIN")
    reader.execute("SELECT COUNT(*) FROM sessions").fetchone()
    with pytest.raises(sqlite3.OperationalError, match="locked"), store.exclusive():
        travel("commit-blocked", "cafe")
    assert not store._db.in_transaction
    reader.execute("COMMIT")
    reader.close()

    assert store.load(case, SESSION_ID).to_snapshot() == before
    with store.exclusive():
        travel("after-unlock", "cafe")
    assert store.load(case, SESSION_ID).to_snapshot() != before
    store.close()


def test_action_result_lookup_over_mcp(db_path, case, contract):
    """#61 3-3: 적용 여부를 모를 때 같은 주체가 결과를 조회한다. 조회는 상태를 바꾸지 않는다."""

    async def script(session, call):
        present = await call(
            "present_evidence",
            {
                "sessionId": SESSION_ID,
                "requestId": "mcp-p1",
                "npcId": "yeojin",
                "evidenceId": "E02",
            },
        )
        lookup = {"sessionId": SESSION_ID, "requestId": "mcp-p1"}
        return {
            "present": present,
            "found": await call("get_action_result", lookup),
            "npc": await call("get_action_result", lookup, "haewon"),
            "missing": await call(
                "get_action_result", {"sessionId": SESSION_ID, "requestId": "never-sent"}
            ),
            "http": await call(
                "get_action_result", {"sessionId": SESSION_ID, "requestId": "setup-0"}
            ),
        }

    results = run_client(db_path, script)
    event_id = results["present"][1]["eventId"]
    before = stored(case, db_path).to_snapshot()
    assert results["found"] == (
        False,
        {
            "status": "found",
            "receipt": {
                "status": "accepted",
                "requestId": "mcp-p1",
                "eventId": event_id,
                "replayed": True,
            },
        },
    )
    # 요청 기록은 주체별이다. NPC는 조사관의 요청 결과를 볼 수 없다.
    assert results["npc"] == (False, {"status": "unconfirmed"})
    assert results["missing"] == (False, {"status": "unconfirmed"})
    assert results["http"][0] is True and results["http"][1]["code"] == "REQUEST_CONFLICT"
    for name in ("found", "npc", "missing"):
        contract(
            {
                "contractVersion": 1,
                "name": "get_action_result",
                "outcome": {"kind": "ok", "value": results[name][1]},
            },
            "VersionedResult",
            schema="mcp",
        )
    assert stored(case, db_path).to_snapshot() == before
