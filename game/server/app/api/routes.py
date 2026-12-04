"""브라우저용 HTTP 라우트.

`GET/POST /api/session`, `POST /api/actions`와 `{result, state}` 응답은 #5 공통 계약 초안을 따른다.
브라우저 세션은 HttpOnly 쿠키로 식별하고, 요청 본문의 sessionId와 대조한다.

- `GET/POST /api/notebook`: 수첩 조회·기록(#6). 본문과 결과는 MCP `get_investigation_records`·
  `add_investigation_record`의 인자·`WriteReceipt`와 같다.
- `GET /api/deduction`: 최종 추리 화면(#13)의 주장·선택지와 이미 내린 판정. 정답과 근거 조합은 넣지 않는다.
  제출은 `POST /api/actions`의 `submit_deduction`이다(#15).
"""

import json
import threading
import uuid
from typing import Any

from app.game.case_data import CaseDefinition
from app.game.session import GameSession, RecordRequestError, Responder, error
from app.game.store import SessionStore
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

COOKIE_NAME = "muyeon"
MAX_BODY_BYTES = 8192
STATUS_BY_ERROR = {
    "INVALID_REQUEST": 400,
    "SESSION_MISMATCH": 409,
    "REQUEST_CONFLICT": 409,
    "STALE_STATE": 409,
    "RESPONSE_UNAVAILABLE": 503,
}
VERDICT_FIELDS = ("verdictId", "ending", "caseSolved", "reactionStatus", "claims")


def _json(status: int, body: dict[str, Any]) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={"Cache-Control": "no-store"})


def _set_cookie(response: JSONResponse, session_id: str) -> None:
    response.set_cookie(COOKIE_NAME, session_id, httponly=True, samesite="lax", path="/")


def create_router(
    case: CaseDefinition, store: SessionStore, responder: Responder | None = None
) -> APIRouter:
    router = APIRouter(prefix="/api")
    lock = threading.Lock()

    def current(request: Request) -> GameSession | None:
        session_id = request.cookies.get(COOKIE_NAME)
        return store.load(case, session_id) if session_id else None

    def start(previous: GameSession | None) -> GameSession:
        if previous is not None:
            store.delete(previous.session_id)
        session = GameSession.new(case, uuid.uuid4().hex)
        store.save(session)
        return session

    @router.get("/session")
    def get_session(request: Request) -> JSONResponse:
        """현재 세션을 복원한다. 쿠키가 없거나 복원할 수 없으면 새 세션을 시작한다."""
        with lock, store.exclusive():
            session = current(request)
            created = session is None
            if created:
                session = start(None)
            response = _json(200, session.public_state())
        if created:
            _set_cookie(response, session.session_id)
        return response

    @router.post("/session")
    def reset_session(request: Request) -> JSONResponse:
        """새 조사: 같은 초기 조건으로 새 세션을 만들고 이전 세션 기록을 지운다."""
        with lock, store.exclusive():
            session = start(current(request))
            response = _json(200, session.public_state())
        _set_cookie(response, session.session_id)
        return response

    async def read_json(request: Request) -> tuple[Any, JSONResponse | None]:
        if not request.headers.get("content-type", "").startswith("application/json"):
            return None, _json(
                415, {"result": {"status": "rejected", "error": error("INVALID_REQUEST")}}
            )
        raw = await request.body()
        try:
            if len(raw) > MAX_BODY_BYTES:
                raise ValueError("body too large")
            return json.loads(raw), None
        except ValueError:
            return None, _json(
                400, {"result": {"status": "rejected", "error": error("INVALID_REQUEST")}}
            )

    def mismatch() -> JSONResponse:
        return _json(409, {"result": {"status": "rejected", "error": error("SESSION_MISMATCH")}})

    @router.get("/notebook")
    def get_notebook(request: Request) -> JSONResponse:
        with lock:
            session = current(request)
            if session is None:
                return mismatch()
            return _json(200, {"records": session.notebook_records()})

    @router.post("/notebook")
    async def post_notebook(request: Request) -> JSONResponse:
        body, failure = await read_json(request)
        if failure is not None:
            return failure
        with lock, store.exclusive():
            session = current(request)
            if session is None:
                return mismatch()
            try:
                result = session.add_record(body)
            except RecordRequestError as exc:
                status = STATUS_BY_ERROR[exc.code]
                return _json(status, {"result": {"status": "rejected", "error": error(exc.code)}})
            store.save(session)
            payload = {
                "result": result,
                "records": session.notebook_records(),
                "stateVersion": session.state_version,
            }
        if result["status"] == "accepted":
            return _json(200, payload)
        return _json(STATUS_BY_ERROR.get(result["error"]["code"], 403), payload)

    @router.get("/deduction")
    def get_deduction(request: Request) -> JSONResponse:
        with lock:
            session = current(request)
            if session is None:
                return mismatch()
            verdict = session.verdict
            return _json(
                200,
                {
                    "claims": case.deduction.public_options(),
                    "verdict": ({key: verdict[key] for key in VERDICT_FIELDS} if verdict else None),
                    "ending": dict(case.deduction.endings[verdict["ending"]]) if verdict else None,
                },
            )

    @router.post("/actions")
    async def post_action(request: Request) -> JSONResponse:
        body, failure = await read_json(request)
        if failure is not None:
            return failure
        with lock, store.exclusive():
            session = current(request)
            if session is None:
                return mismatch()
            result = session.act(body, responder)
            if result["status"] != "failed":
                store.save(session)
            state = session.public_state()
        if result["status"] == "accepted":
            status = 200
        else:
            status = STATUS_BY_ERROR.get(result["error"]["code"], 403)
        return _json(status, {"result": result, "state": state})

    return router
