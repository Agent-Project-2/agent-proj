import json

import pytest
from app.api.routes import COOKIE_NAME
from app.game.case_data import load_case
from app.game.session import GameSession
from app.game.store import SessionStore
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "game.sqlite3"


def client_for(db_path, responder=None):
    return TestClient(create_app(db_path, responder))


def act(client, state, request_id, action):
    return client.post(
        "/api/actions",
        json={"sessionId": state["sessionId"], "requestId": request_id, "action": action},
    )


def test_get_session_creates_and_then_restores(db_path, contract):
    with client_for(db_path) as client:
        first = client.get("/api/session")
        assert first.status_code == 200 and COOKIE_NAME in first.cookies
        contract(first.json(), "PublicSession")
        again = client.get("/api/session")
        assert again.json() == first.json()


def test_action_response_and_reconnect_after_restart(db_path, contract):
    with client_for(db_path) as client:
        state = client.get("/api/session").json()
        response = act(client, state, "r-1", {"type": "travel", "locationId": "clinic"})
        assert response.status_code == 200
        contract(response.json(), "ActionResponse")
        cookie = client.cookies.get(COOKIE_NAME)
        saved = response.json()["state"]

    with client_for(db_path) as restarted:
        restarted.cookies.set(COOKIE_NAME, cookie)
        restored = restarted.get("/api/session").json()
        assert restored == saved
        replay = act(restarted, restored, "r-1", {"type": "travel", "locationId": "clinic"})
        assert replay.json()["result"]["replayed"] is True
        assert replay.json()["state"]["events"] == saved["events"]


def test_new_investigation_resets_and_blocks_old_session(db_path):
    with client_for(db_path) as client:
        old = client.get("/api/session").json()
        act(client, old, "r-1", {"type": "travel", "locationId": "cafe"})
        fresh = client.post("/api/session").json()
        assert fresh["sessionId"] != old["sessionId"]
        assert (fresh["locationId"], fresh["gameMinute"], len(fresh["events"])) == (
            "square",
            840,
            1,
        )
        late = act(client, old, "r-2", {"type": "travel", "locationId": "office"})
        assert late.status_code == 409
        assert late.json()["result"]["error"]["code"] == "SESSION_MISMATCH"
    store = SessionStore(db_path)
    assert store.load(load_case(), old["sessionId"]) is None
    store.close()


def test_error_status_codes(db_path):
    with client_for(db_path) as client:
        state = client.get("/api/session").json()
        not_json = client.post("/api/actions", content="x", headers={"content-type": "text/plain"})
        assert not_json.status_code == 415
        broken = client.post(
            "/api/actions", content="{", headers={"content-type": "application/json"}
        )
        assert broken.status_code == 400
        for bad_type in (["travel"], {"name": "travel"}):
            malformed = act(client, state, "r-0", {"type": bad_type, "locationId": "cafe"})
            assert malformed.status_code == 400
            assert malformed.json()["result"]["error"]["code"] == "INVALID_REQUEST"
        null_version = client.post(
            "/api/actions",
            json={
                "sessionId": state["sessionId"],
                "requestId": "r-0",
                "action": {"type": "travel", "locationId": "cafe"},
                "expectedStateVersion": None,
            },
        )
        assert null_version.status_code == 400
        forbidden = act(
            client,
            state,
            "r-1",
            {"type": "present_evidence", "npcId": "dohyeon", "evidenceId": "E04"},
        )
        assert forbidden.status_code == 403
        assert forbidden.json()["result"]["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"
        unavailable = act(
            client, state, "r-2", {"type": "question", "npcId": "dohyeon", "text": "질문"}
        )
        assert unavailable.status_code == 503
        conflict = act(client, state, "r-1", {"type": "travel", "locationId": "cafe"})
        assert conflict.status_code == 409


def test_actions_without_cookie_are_session_mismatch(db_path):
    with client_for(db_path) as client:
        response = client.post(
            "/api/actions",
            json={
                "sessionId": "x",
                "requestId": "r-1",
                "action": {"type": "travel", "locationId": "cafe"},
            },
        )
        assert response.status_code == 409


def test_responder_is_used_for_interview(db_path):
    with client_for(db_path, lambda context: f"{context['npcId']} 응답") as client:
        state = client.get("/api/session").json()
        response = act(
            client, state, "r-1", {"type": "question", "npcId": "dohyeon", "text": "질문"}
        )
        body = response.json()
        assert body["result"]["message"] == "dohyeon 응답"
        assert body["state"]["interviews"]["dohyeon"][0]["text"] == "dohyeon 응답"


def test_incompatible_snapshot_starts_new_session(db_path):
    store = SessionStore(db_path)
    store._db.execute(
        "INSERT INTO sessions VALUES ('legacy', 'case-01', 'case-00', '{\"snapshotVersion\": 0}', '')"
    )
    store._db.commit()
    store.close()
    with client_for(db_path) as client:
        client.cookies.set(COOKIE_NAME, "legacy")
        state = client.get("/api/session").json()
        assert state["sessionId"] != "legacy"


def test_version_one_snapshot_starts_new_session_and_keeps_original(db_path):
    """#76 합의: 형식 1 저장본은 복원하지 않고 새 세션을 시작하되, 원본 행은 지우지 않는다."""
    store = SessionStore(db_path)
    legacy = GameSession.new(load_case(), "legacy-v1").to_snapshot()
    legacy["snapshotVersion"] = 1
    legacy["state"]["receipts"] = {}
    original = json.dumps(legacy, ensure_ascii=False)
    store._db.execute(
        "INSERT INTO sessions VALUES ('legacy-v1', ?, ?, ?, '')",
        (legacy["caseId"], legacy["caseVersion"], original),
    )
    store._db.commit()
    store.close()
    with client_for(db_path) as client:
        client.cookies.set(COOKIE_NAME, "legacy-v1")
        state = client.get("/api/session").json()
        assert state["sessionId"] != "legacy-v1"
    store = SessionStore(db_path)
    row = store._db.execute(
        "SELECT snapshot FROM sessions WHERE session_id = 'legacy-v1'"
    ).fetchone()
    store.close()
    assert row == (original,)


def test_client_mock_is_served_without_shadowing_api(db_path, tmp_path):
    client_dir = tmp_path / "client"
    (client_dir / "src").mkdir(parents=True)
    (client_dir / "index.html").write_text("<!doctype html><title>무연리</title>", encoding="utf-8")
    (client_dir / "src" / "app.js").write_text("export {};", encoding="utf-8")
    with TestClient(create_app(db_path, client_dir=client_dir)) as client:
        page = client.get("/")
        assert page.status_code == 200 and "무연리" in page.text
        assert client.get("/src/app.js").status_code == 200
        assert client.get("/api/session").json()["caseId"] == "case-01"
        assert client.get("/missing.js").status_code == 404
        # 화면 폴더 밖의 서버 데이터는 제공하지 않는다.
        assert client.get("/../server/app/game/data/case-01.json").status_code == 404
        assert client.get("/%2e%2e/server/app/game/data/case-01.json").status_code == 404


def test_real_client_directory_is_served(db_path):
    with TestClient(create_app(db_path)) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert '<script type="module" src="/src/casebook.js">' in page.text


def test_mock_responder_is_labelled_and_records_interview(db_path):
    from app.game.mock_responder import mock_responder

    with client_for(db_path, mock_responder) as client:
        state = client.get("/api/session").json()
        response = act(client, state, "r-1", {"type": "question", "npcId": "dohyeon", "text": "?"})
        assert response.status_code == 200
        assert response.json()["result"]["message"].startswith("[Mock 응답]")
        presented = act(
            client,
            state,
            "r-2",
            {"type": "present_evidence", "npcId": "dohyeon", "evidenceId": "E01"},
        )
        assert "도현의 자백서" in presented.json()["result"]["message"]
