"""#6 수첩 데이터: 공개 증거·진술·출처와 연결·모순 기록의 저장·조회(TodoList 2-3).

같은 규칙을 세션 메서드, MCP 도구 Mock(`get_investigation_records`·`add_investigation_record`),
HTTP(`/api/notebook`) 세 경로에서 확인한다.
"""

import json

import pytest
from app.api.routes import COOKIE_NAME
from app.game.session import GameSession, RecordRequestError
from app.main import create_app
from app.mcp.game_tools import Principal, call_game_tool
from fastapi.testclient import TestClient

INVESTIGATOR = Principal.investigator()


def reply(context):
    return "그날 저녁엔 진료소에 있었습니다."


@pytest.fixture
def session(case):
    """E01·E02·E03을 확보하고 선우와 한 번 면담한 세션."""
    session = GameSession.new(case, "s-1")
    steps = [
        {"type": "travel", "locationId": "office"},
        {"type": "inspect", "objectId": "scene-report"},
        {"type": "inspect", "objectId": "pass"},
        {"type": "travel", "locationId": "clinic"},
        {"type": "question", "npcId": "seonwoo", "text": "어제 저녁 어디 있었나요?"},
    ]
    for index, action in enumerate(steps):
        payload = {"sessionId": "s-1", "requestId": f"setup-{index}", "action": action}
        assert session.act(payload, reply)["status"] == "accepted"
    return session


def statement_id(session):
    return session.public_state()["interviews"]["seonwoo"][0]["eventId"]


def arguments(session, request_id="n-1", **record):
    return {
        "sessionId": session.session_id,
        "requestId": request_id,
        "causationEventId": session.public_state()["events"][-1]["eventId"],
        "record": {
            "kind": "contradiction",
            "summary": "출입증은 현장에 있었지만 선우는 진료소에 있었다고 말한다.",
            "basisRefs": [
                {"type": "evidence", "id": "E03"},
                {"type": "statement", "id": statement_id(session)},
            ],
            **record,
        },
    }


def test_records_list_public_evidence_and_statements_with_sources(session, contract):
    records = session.notebook_records()
    for record in records:
        contract(record, "NotebookRecord")
    kinds = [(record["kind"], record["id"]) for record in records]
    assert ("evidence", "evidence.E01") in kinds
    assert ("evidence", "evidence.E03") in kinds
    statement = next(record for record in records if record["kind"] == "statement")
    assert statement["summary"].startswith("이선우: ")
    assert statement["basisRefs"] == [{"type": "statement", "id": statement_id(session)}]
    e03 = next(record for record in records if record["id"] == "evidence.E03")
    assert "현장 조사반" in e03["summary"]
    minutes = [record["gameMinute"] for record in records]
    assert minutes == sorted(minutes)


def test_records_never_include_unacquired_evidence(session, case):
    text = json.dumps(session.notebook_records(), ensure_ascii=False)
    for evidence_id, item in case.evidence.items():
        if evidence_id not in {"E01", "E02", "E03"}:
            assert item["title"] not in text


def test_contradiction_is_saved_once_and_listed(session, contract):
    version = session.state_version
    minute = session.game_minute
    receipt = session.add_record(arguments(session))
    contract(receipt, "WriteReceipt", schema="mcp")
    assert receipt == {
        "status": "accepted",
        "requestId": "n-1",
        "eventId": "note-1",
        "replayed": False,
    }
    assert session.state_version == version + 1
    assert session.game_minute == minute
    saved = [record for record in session.notebook_records() if record["id"] == "note-1"]
    assert len(saved) == 1
    assert saved[0]["kind"] == "contradiction"
    assert saved[0]["gameMinute"] == minute

    replay = session.add_record(arguments(session))
    assert replay == {**receipt, "replayed": True}
    assert session.state_version == version + 1
    assert [r["id"] for r in session.notebook_records()].count("note-1") == 1


def test_same_request_id_with_other_record_conflicts(session):
    session.add_record(arguments(session))
    other = session.add_record(arguments(session, kind="link"))
    assert other["error"]["code"] == "REQUEST_CONFLICT"


def test_unowned_basis_is_rejected_without_leaking(session, contract):
    args = arguments(
        session, basisRefs=[{"type": "evidence", "id": "E01"}, {"type": "evidence", "id": "E09"}]
    )
    receipt = session.add_record(args)
    contract(receipt, "WriteReceipt", schema="mcp")
    assert receipt["status"] == "rejected"
    assert receipt["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"
    assert "E09" not in receipt["error"]["message"]
    assert not any(record["id"].startswith("note-") for record in session.notebook_records())
    # 규칙상 거절도 요청 기록에 남아 재전송에 같은 결과를 준다.
    assert session.add_record(args) == receipt


def test_statement_from_unknown_event_is_rejected(session):
    args = arguments(
        session, basisRefs=[{"type": "statement", "id": "ev-1"}, {"type": "evidence", "id": "E01"}]
    )
    assert session.add_record(args)["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"


def test_stale_state_is_stored_and_retried_with_new_id(session):
    args = {**arguments(session), "expectedStateVersion": 0}
    stale = session.add_record(args)
    assert stale["error"]["code"] == "STALE_STATE"
    # 같은 요청의 재전송은 기록된 STALE_STATE를 그대로 받는다(WriteReceipt 거절에는 replayed가 없다).
    assert session.add_record(args) == stale
    same_id = {**arguments(session), "expectedStateVersion": session.state_version}
    assert session.add_record(same_id)["error"]["code"] == "REQUEST_CONFLICT"
    fresh = {**same_id, "requestId": "note-r-2"}
    assert session.add_record(fresh)["status"] == "accepted"


@pytest.mark.parametrize(
    "change",
    [
        lambda a: a.update(record={**a["record"], "kind": "evidence"}),
        lambda a: a.update(record={**a["record"], "summary": "   "}),
        lambda a: a.update(record={**a["record"], "summary": "x" * 2001}),
        lambda a: a.update(record={**a["record"], "basisRefs": a["record"]["basisRefs"][:1]}),
        lambda a: a.update(record={**a["record"], "basisRefs": [a["record"]["basisRefs"][0]] * 2}),
        lambda a: a.update(record={**a["record"], "extra": 1}),
        lambda a: a.update(causationEventId="ev-999"),
        lambda a: a.pop("causationEventId"),
        lambda a: a.update(requestId="bad id"),
        lambda a: a.update(expectedStateVersion=True),
        lambda a: a.update(record={**a["record"], "kind": ["link"]}),
        lambda a: a.update(record={**a["record"], "kind": {"link": 1}}),
        lambda a: a.update(
            record={**a["record"], "basisRefs": [{"type": ["evidence"], "id": "E03"}]}
        ),
        lambda a: a.update(record={**a["record"], "basisRefs": [{"type": {}, "id": "E03"}]}),
    ],
)
def test_malformed_records_are_invalid(session, change):
    before = [record["id"] for record in session.notebook_records()]
    args = arguments(session)
    change(args)
    with pytest.raises(RecordRequestError) as raised:
        session.add_record(args)
    assert raised.value.code == "INVALID_REQUEST"
    assert [record["id"] for record in session.notebook_records()] == before


def test_inference_needs_only_one_basis(session):
    args = arguments(session, kind="inference", basisRefs=[{"type": "evidence", "id": "E02"}])
    assert session.add_record(args)["status"] == "accepted"


def test_other_session_is_rejected(session):
    args = {**arguments(session), "sessionId": "other"}
    with pytest.raises(RecordRequestError) as raised:
        session.add_record(args)
    assert raised.value.code == "SESSION_MISMATCH"


def test_records_survive_snapshot(session, case):
    session.add_record(arguments(session))
    restored = GameSession.from_snapshot(case, session.to_snapshot())
    assert restored.notebook_records() == session.notebook_records()
    assert restored.add_record(arguments(restored))["replayed"] is True


def test_mcp_tools_read_and_write_notebook(session, contract):
    call = {"name": "add_investigation_record", "arguments": arguments(session)}
    contract(call, "Call", schema="mcp")
    result = call_game_tool(session, INVESTIGATOR, call)
    contract(result, "VersionedResult", schema="mcp")
    assert result["outcome"]["value"]["status"] == "accepted"

    read = {"name": "get_investigation_records", "arguments": {"sessionId": session.session_id}}
    contract(read, "Call", schema="mcp")
    listed = call_game_tool(session, INVESTIGATOR, read)
    contract(listed, "VersionedResult", schema="mcp")
    assert listed["outcome"]["value"]["records"] == session.notebook_records()


@pytest.mark.parametrize("name", ["get_investigation_records", "add_investigation_record"])
def test_npc_cannot_use_notebook_tools(session, name):
    payload = (
        {"name": name, "arguments": arguments(session)}
        if name == "add_investigation_record"
        else {"name": name, "arguments": {"sessionId": session.session_id}}
    )
    result = call_game_tool(session, Principal.npc("haewon"), payload)
    assert result["outcome"]["error"]["code"] == "FORBIDDEN"


def test_malformed_record_tool_call_is_tool_error(session, contract):
    payload = {"name": "add_investigation_record", "arguments": {"sessionId": session.session_id}}
    result = call_game_tool(session, INVESTIGATOR, payload)
    contract(result, "VersionedResult", schema="mcp")
    assert result["outcome"] == {
        "kind": "error",
        "error": {"code": "INVALID_REQUEST", "message": "요청 내용을 확인해 주세요."},
    }


def test_http_notebook_round_trip_and_reopen(tmp_path, case, contract):
    db_path = tmp_path / "game.sqlite3"
    app = create_app(db_path, reply)
    with TestClient(app) as client:
        state = client.get("/api/session").json()
        sid = state["sessionId"]
        listed = client.get("/api/notebook").json()["records"]
        assert [record["id"] for record in listed] == ["evidence.E01"]
        body = {
            "sessionId": sid,
            "requestId": "web-1",
            "causationEventId": state["events"][-1]["eventId"],
            "record": {
                "kind": "inference",
                "summary": "자백서의 시각부터 확인해야 한다.",
                "basisRefs": [{"type": "evidence", "id": "E01"}],
            },
        }
        response = client.post("/api/notebook", json=body)
        assert response.status_code == 200
        payload = response.json()
        contract(payload["result"], "WriteReceipt", schema="mcp")
        assert payload["stateVersion"] == state["stateVersion"] + 1
        assert payload["records"][-1]["id"] == "note-1"

        unowned = {**body, "requestId": "web-2"}
        unowned["record"] = {**body["record"], "basisRefs": [{"type": "evidence", "id": "E11"}]}
        assert client.post("/api/notebook", json=unowned).status_code == 403
        bad = {**body, "requestId": "web-3", "record": {"kind": "link"}}
        assert client.post("/api/notebook", json=bad).status_code == 400
        assert (
            client.post(
                "/api/notebook", content="x", headers={"Content-Type": "text/plain"}
            ).status_code
            == 415
        )

    # 서버를 다시 시작해도 같은 쿠키로 수첩 기록을 다시 연다.
    with TestClient(create_app(db_path, reply)) as client:
        client.cookies.set(COOKIE_NAME, sid)
        records = client.get("/api/notebook").json()["records"]
        assert [record["id"] for record in records] == ["evidence.E01", "note-1"]


def test_http_notebook_without_session_is_mismatch(tmp_path):
    with TestClient(create_app(tmp_path / "game.sqlite3")) as client:
        assert client.get("/api/notebook").status_code == 409
        assert client.get("/api/deduction").status_code == 409


def test_http_deduction_options_and_verdict(tmp_path, contract):
    with TestClient(create_app(tmp_path / "game.sqlite3")) as client:
        state = client.get("/api/session").json()
        options = client.get("/api/deduction").json()
        assert options["verdict"] is None
        assert len(options["claims"]) == 7
        assert "answer" not in json.dumps(options)
        body = {
            "sessionId": state["sessionId"],
            "requestId": "verdict-1",
            "action": {
                "type": "submit_deduction",
                "claims": [
                    {
                        "claimType": "culprit",
                        "valueId": "taeseok",
                        "basisRefs": [{"type": "evidence", "id": "E01"}],
                    }
                ],
            },
        }
        response = client.post("/api/actions", json=body)
        assert response.status_code == 200
        contract(response.json(), "ActionResponse")
        assert response.json()["result"]["verdict"]["ending"] == "bad"
        after = client.get("/api/deduction").json()
        contract(after["verdict"], "Verdict")
        assert after["verdict"]["ending"] == "bad"
        assert after["ending"]["title"] == "아버지와 아들"


@pytest.mark.parametrize(
    "record",
    [
        {
            "kind": ["inference"],
            "summary": "형식 오류",
            "basisRefs": [{"type": "evidence", "id": "E01"}],
        },
        {
            "kind": "inference",
            "summary": "형식 오류",
            "basisRefs": [{"type": ["evidence"], "id": "E01"}],
        },
    ],
)
def test_http_notebook_rejects_non_string_kinds_without_saving(tmp_path, record):
    """잘못된 타입의 종류는 서버 오류가 아니라 400 INVALID_REQUEST로 답하고 기록을 남기지 않는다."""
    with TestClient(create_app(tmp_path / "game.sqlite3", reply)) as client:
        state = client.get("/api/session").json()
        before = client.get("/api/notebook").json()
        body = {
            "sessionId": state["sessionId"],
            "requestId": "web-bad-type",
            "causationEventId": state["events"][-1]["eventId"],
            "record": record,
        }
        response = client.post("/api/notebook", json=body)
        assert response.status_code == 400
        assert response.json()["result"]["error"]["code"] == "INVALID_REQUEST"
        assert client.get("/api/notebook").json() == before
        assert client.get("/api/session").json()["stateVersion"] == state["stateVersion"]


def test_http_deduction_rejects_non_string_claim_type_without_verdict(tmp_path):
    """잘못된 타입의 주장 종류는 400 INVALID_REQUEST로 답하고 판정을 남기지 않는다."""
    with TestClient(create_app(tmp_path / "game.sqlite3")) as client:
        state = client.get("/api/session").json()
        body = {
            "sessionId": state["sessionId"],
            "requestId": "verdict-bad-type",
            "action": {
                "type": "submit_deduction",
                "claims": [
                    {
                        "claimType": ["culprit"],
                        "valueId": "taeseok",
                        "basisRefs": [{"type": "evidence", "id": "E01"}],
                    }
                ],
            },
        }
        response = client.post("/api/actions", json=body)
        assert response.status_code == 400
        assert response.json()["result"]["error"]["code"] == "INVALID_REQUEST"
        assert client.get("/api/deduction").json()["verdict"] is None
