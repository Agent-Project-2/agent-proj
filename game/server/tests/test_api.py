import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor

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
            {"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E04"},
        )
        assert forbidden.status_code == 403
        assert forbidden.json()["result"]["error"]["code"] == "EVIDENCE_NOT_ACQUIRED"
        unavailable = act(
            client, state, "r-2", {"type": "question", "npcId": "taeseok", "text": "질문"}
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
            client, state, "r-1", {"type": "question", "npcId": "taeseok", "text": "질문"}
        )
        body = response.json()
        assert body["result"]["message"] == "taeseok 응답"
        assert body["state"]["interviews"]["taeseok"][0]["text"] == "taeseok 응답"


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
        response = act(client, state, "r-1", {"type": "question", "npcId": "taeseok", "text": "?"})
        assert response.status_code == 200
        assert response.json()["result"]["message"].startswith("[Mock 응답]")
        presented = act(
            client,
            state,
            "r-2",
            {"type": "present_evidence", "npcId": "taeseok", "evidenceId": "E01"},
        )
        assert "태석의 자백서" in presented.json()["result"]["message"]


def initializer_app(db_path, initializer):
    return TestClient(create_app(db_path, npc_initializer=initializer))


def confirm(request):
    return {"status": "initialized", **request}


def test_new_session_is_activated_only_after_npc_initialization(db_path):
    """#61 5-3: 새 세션은 비활성으로 저장되고, 초기화 확인 뒤 활성화된 다음 이전 세션이 지워진다."""
    seen = []

    def initializer(request):
        store = SessionStore(db_path)
        try:
            seen.append(
                {
                    "request": request,
                    "saved": store._read(load_case(), request["sessionId"]) is not None,
                    "active": store.load(load_case(), request["sessionId"]) is not None,
                    "previous": [
                        sid
                        for (sid,) in store._db.execute("SELECT session_id FROM sessions")
                        if sid != request["sessionId"]
                    ],
                }
            )
        finally:
            store.close()
        return confirm(request)

    with initializer_app(db_path, initializer) as client:
        old = client.get("/api/session").json()
        fresh = client.post("/api/session")
        assert fresh.status_code == 200
        new_id = fresh.json()["sessionId"]
    case = load_case()
    assert seen[-1]["request"] == {
        "sessionId": new_id,
        "caseId": case.case_id,
        "caseVersion": case.case_version,
    }
    # 초기화 중에는 새 세션이 저장돼 있지만 비활성이고, 이전 세션은 아직 남아 있다.
    assert (seen[-1]["saved"], seen[-1]["active"]) == (True, False)
    assert seen[-1]["previous"] == [old["sessionId"]]
    store = SessionStore(db_path)
    assert store.load(case, new_id) is not None
    assert store.load(case, old["sessionId"]) is None
    assert not store.is_pending(new_id)


@pytest.mark.parametrize(
    "failure",
    [
        "raise",
        "rejected",
        "other-version",
        "other-session",
    ],
)
def test_failed_initialization_keeps_previous_session_and_retries_same_id(db_path, failure):
    calls = []
    fail = [True]

    def initializer(request):
        calls.append(request["sessionId"])
        if not fail[0]:
            return confirm(request)
        if failure == "raise":
            raise TimeoutError("NPC 호스트 응답 없음")
        if failure == "rejected":
            return {"status": "rejected", "error": {"code": "STALE_STATE", "message": "x"}}
        if failure == "other-version":
            return confirm({**request, "caseVersion": "case-01-old"})
        return confirm({**request, "sessionId": "someone-else"})

    with initializer_app(db_path, lambda request: confirm(request)) as setup:
        old = setup.get("/api/session").json()
        cookie = setup.cookies.get(COOKIE_NAME)
    with initializer_app(db_path, initializer) as client:
        client.cookies.set(COOKIE_NAME, cookie)
        failed = client.post("/api/session")
        assert failed.status_code == 503
        assert failed.json()["result"]["error"]["code"] == "RESPONSE_UNAVAILABLE"
        assert failed.json()["result"]["application"] == "not_sent"
        assert client.cookies.get(COOKIE_NAME) == cookie
        # 기존 세션은 그대로 쓸 수 있다.
        moved = act(client, old, "r-1", {"type": "travel", "locationId": "cafe"})
        assert moved.status_code == 200
        # 비활성 세션에는 어떤 요청도 적용되지 않는다.
        pending_id = calls[0]
        client.cookies.set(COOKIE_NAME, pending_id)
        late = act(
            client, {"sessionId": pending_id}, "r-2", {"type": "travel", "locationId": "office"}
        )
        assert late.json()["result"]["error"]["code"] == "SESSION_MISMATCH"
        client.cookies.set(COOKIE_NAME, cookie)
        # 다시 "새 조사"를 누르면 같은 비활성 세션으로 재시도한다.
        fail[0] = False
        retried = client.post("/api/session")
        assert retried.status_code == 200
        assert retried.json()["sessionId"] == pending_id == calls[1]
    store = SessionStore(db_path)
    assert store.load(load_case(), old["sessionId"]) is None


def test_first_visit_initialization_failure_leaves_no_session(db_path):
    def initializer(request):
        raise ConnectionError("NPC 호스트 연결 실패")

    with initializer_app(db_path, initializer) as client:
        response = client.get("/api/session")
        assert response.status_code == 503 and COOKIE_NAME not in response.cookies
    store = SessionStore(db_path)
    assert store._db.execute("SELECT COUNT(*) FROM sessions").fetchone() == (0,)
    assert store._db.execute("SELECT COUNT(*) FROM pending_sessions").fetchone() == (0,)


def active_session_ids(db_path):
    store = SessionStore(db_path)
    try:
        return sorted(
            sid
            for (sid,) in store._db.execute("SELECT session_id FROM sessions")
            if store.load(load_case(), sid) is not None
        )
    finally:
        store.close()


def test_concurrent_new_session_requests_activate_one_session(db_path):
    """같은 이전 세션의 "새 조사" 두 건이 초기화 중에 겹쳐도 활성 세션은 하나만 생긴다.

    HTTP 서버가 여러 프로세스여도 같은지 보려고 잠금을 공유하지 않는 앱 두 개로 보낸다.
    """
    both_initializing = threading.Barrier(2, timeout=5)
    calls = []

    def initializer(request):
        calls.append(request["sessionId"])
        both_initializing.wait()
        return confirm(request)

    with initializer_app(db_path, confirm) as setup:
        old = setup.get("/api/session").json()
        cookie = setup.cookies.get(COOKIE_NAME)
    with (
        initializer_app(db_path, initializer) as first,
        initializer_app(db_path, initializer) as second,
    ):
        for client in (first, second):
            client.cookies.set(COOKIE_NAME, cookie)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda client: client.post("/api/session"), (first, second)))
    assert [response.status_code for response in responses] == [200, 200]
    new_ids = {response.json()["sessionId"] for response in responses}
    assert len(new_ids) == 1 and old["sessionId"] not in new_ids
    # 두 요청 모두 같은 비활성 세션을 초기화했고, 그 세션 하나만 활성이다.
    assert set(calls) == new_ids and len(calls) == 2
    assert active_session_ids(db_path) == sorted(new_ids)
    assert all(response.cookies.get(COOKIE_NAME) in new_ids for response in responses)


def test_late_new_session_request_with_replaced_cookie_returns_replacement(db_path):
    """다른 요청이 이전 세션을 대체한 뒤 도착한 "새 조사"·복원은 새 세션을 또 만들지 않는다."""
    calls = []

    def initializer(request):
        calls.append(request["sessionId"])
        return confirm(request)

    with initializer_app(db_path, initializer) as client:
        old = client.get("/api/session").json()
        stale = client.cookies.get(COOKIE_NAME)
        fresh = client.post("/api/session").json()
        replaced = act(client, fresh, "r-1", {"type": "travel", "locationId": "cafe"}).json()
        assert replaced["result"]["status"] == "accepted"
        initialized_before = len(calls)
        for method in ("post", "get"):
            client.cookies.clear()
            client.cookies.set(COOKIE_NAME, stale)
            late = getattr(client, method)("/api/session")
            assert late.status_code == 200
            # 대체한 세션의 현재 상태(이동 반영)를 그대로 돌려주고 쿠키도 그 세션으로 맞춘다.
            assert late.json() == replaced["state"]
            assert late.cookies.get(COOKIE_NAME) == fresh["sessionId"]
        assert len(calls) == initialized_before
    assert active_session_ids(db_path) == [fresh["sessionId"]]
    assert old["sessionId"] != fresh["sessionId"]


def structured(context, **fields):
    return {
        "sessionId": context["sessionId"],
        "requestId": context["requestId"],
        "npcId": context["npcId"],
        "status": "proposed",
        "basisRefs": [],
        "decision": {"decision": "withhold", "reason": "no_candidate"},
        **fields,
    }


def acquire_e04(client, state, prefix):
    """기록관에서 E04(생존 기록)를 확보하고 강태석이 머무는 광장으로 돌아온다.

    #182(PR #200 합의): 태석의 보호 동기 진술은 E04를 확보한 뒤에만 열린다.
    """
    for index, action in enumerate(
        [
            {"type": "travel", "locationId": "archive"},
            {"type": "inspect", "objectId": "call"},
            {"type": "travel", "locationId": "square"},
        ]
    ):
        assert act(client, state, f"{prefix}-{index}", action).status_code == 200


def test_structured_testimony_over_http(db_path, contract):
    """#82·#76: 공식 진술 제안은 서버가 승인하면 testimony와 statementId로 돌아온다."""

    def responder(context):
        return structured(context, statementCandidateId="taeseok-protection-motive")

    with client_for(db_path, responder) as client:
        state = client.get("/api/session").json()
        acquire_e04(client, state, "e04")
        body = act(
            client, state, "r-1", {"type": "persuade", "npcId": "taeseok", "text": "말씀해 주세요"}
        ).json()
        contract(body["result"], "ActionResult")
        assert body["result"]["displayKind"] == "testimony"
        assert body["result"]["statementId"] == "st-taeseok-protection-motive"
        records = client.get("/api/notebook").json()["records"]
        assert any(r["id"] == "official.st-taeseok-protection-motive" for r in records)


def test_protection_motive_is_not_approved_before_e04(db_path, contract):
    """#182: 첫 질문에서 핵심 반전(허위 자백의 보호 동기)이 공식 진술로 기록되지 않는다.

    모델이 후보를 골라도 E04 확보 전에는 문맥에 후보가 없고 서버가 승인하지 않는다.
    """
    offered = []

    def responder(context):
        offered.append([item["candidateId"] for item in context.get("statementCandidates") or []])
        return structured(context, statementCandidateId="taeseok-protection-motive")

    with client_for(db_path, responder) as client:
        state = client.get("/api/session").json()
        question = {"type": "question", "npcId": "taeseok", "text": "어제 저녁에 어디 계셨나요?"}
        body = act(client, state, "r-1", question).json()
        contract(body["result"], "ActionResult")
        assert body["result"]["displayKind"] != "testimony"
        assert "statementId" not in body["result"]
        assert "taeseok-protection-motive" not in offered[0]
        records = client.get("/api/notebook").json()["records"]
        assert not any(r["id"].startswith("official.") for r in records)


def test_async_responder_is_awaited_outside_lock(db_path):
    async def responder(context):
        return structured(context, utterance="비동기 응답")

    with client_for(db_path, responder) as client:
        state = client.get("/api/session").json()
        body = act(
            client, state, "r-1", {"type": "question", "npcId": "taeseok", "text": "질문"}
        ).json()
        assert body["result"]["message"] == "비동기 응답"
        assert body["result"]["displayKind"] == "dialogue"


def test_slow_responder_times_out_without_state_change(db_path, monkeypatch):
    monkeypatch.setattr("app.api.routes.INTERVIEW_TIMEOUT_SECONDS", 0.05)

    async def responder(context):
        await asyncio.sleep(1)
        return structured(context, utterance="늦은 응답")

    with client_for(db_path, responder) as client:
        state = client.get("/api/session").json()
        response = act(
            client, state, "r-1", {"type": "question", "npcId": "taeseok", "text": "질문"}
        )
        assert response.status_code == 503
        body = response.json()
        assert body["result"]["application"] == "not_sent"
        assert body["state"] == state


def test_state_change_while_responding_is_not_applied(db_path):
    """응답을 기다리는 사이 세션이 바뀌면 그 응답은 적용하지 않는다(서버·계약 차이 1-4)."""
    calls = []

    def responder(context):
        calls.append(context["stateVersion"])
        if len(calls) == 1:
            # 응답기는 쓰기 잠금 밖에서 불린다. 그사이 다른 요청이 상태를 바꾼다.
            other = client.post(
                "/api/actions",
                json={
                    "sessionId": context["sessionId"],
                    "requestId": "r-other",
                    "action": {"type": "question", "npcId": "taeseok", "text": "다른 질문"},
                },
            )
            assert other.status_code == 200
        return structured(context, utterance=f"응답 {len(calls)}")

    with client_for(db_path, responder) as client:
        state = client.get("/api/session").json()
        response = act(
            client, state, "r-1", {"type": "question", "npcId": "taeseok", "text": "질문"}
        )
        assert response.status_code == 503
        # 그사이 반영된 변화가 있음을 안내하고, 이번 면담이 기록되지 않았음은 그대로 알린다.
        failure = response.json()["result"]
        assert failure["error"]["code"] == "RESPONSE_UNAVAILABLE"
        assert "조사 상태가 바뀌어" in failure["error"]["message"]
        assert failure["application"] == "not_sent"
        turns = response.json()["state"]["interviews"]["taeseok"]
        assert [turn["text"] for turn in turns] == ["응답 2"]
        # 같은 요청 ID로 다시 보내면 최신 문맥으로 다시 묻고 적용한다.
        retried = act(
            client, state, "r-1", {"type": "question", "npcId": "taeseok", "text": "질문"}
        )
        assert retried.status_code == 200
        assert retried.json()["result"]["message"] == "응답 3"


def test_mock_responder_proposes_statement_on_persuade(db_path, contract):
    from app.game.mock_responder import mock_responder

    with client_for(db_path, lambda context: mock_responder(context)) as client:
        state = client.get("/api/session").json()
        acquire_e04(client, state, "e04")
        persuade = {"type": "persuade", "npcId": "taeseok", "text": "사실대로 말씀해 주세요"}
        result = act(client, state, "r-1", persuade).json()["result"]
        contract(result, "ActionResult")
        assert result["displayKind"] == "testimony"
        assert result["message"].startswith("[Mock 응답]")
        # 후보를 모두 쓴 뒤의 설득은 일반 답변이다.
        result = act(client, state, "r-2", persuade).json()["result"]
        assert result["displayKind"] == "dialogue"


def test_relationships_over_http(db_path, contract):
    """#13 3-14: 인물 관계는 화면 전용 조회이며 공개 세션(PublicSession) 형식은 그대로다."""
    with client_for(db_path) as client:
        state = client.get("/api/session").json()
        relations = client.get("/api/relationships").json()["relationships"]
        assert len(relations) == 4 and all(item["facts"] == [] for item in relations)
        act(client, state, "r-1", {"type": "travel", "locationId": "office"})
        body = act(client, state, "r-2", {"type": "inspect", "objectId": "pass"}).json()
        contract(body["state"], "PublicSession")
        relations = client.get("/api/relationships").json()["relationships"]
        facts = {item["id"]: item["facts"] for item in relations}["taeseok-seonwoo"]
        assert [fact["id"] for fact in facts] == ["taeseok-shields-seonwoo"]


def test_relationships_need_session_cookie(db_path):
    with client_for(db_path) as client:
        response = client.get("/api/relationships")
        assert response.status_code == 409
        assert response.json()["result"]["error"]["code"] == "SESSION_MISMATCH"
