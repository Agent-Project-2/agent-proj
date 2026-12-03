"""브라우저용 HTTP 라우트.

`GET/POST /api/session`, `POST /api/actions`와 `{result, state}` 응답은 #5 공통 계약 초안을 따른다.
브라우저 세션은 HttpOnly 쿠키로 식별하고, 요청 본문의 sessionId와 대조한다.
"""

import json
import threading
import uuid
from typing import Any

from app.game.case_data import CaseDefinition
from app.game.session import GameSession, Responder, error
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
        with lock:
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
        with lock:
            session = start(current(request))
            response = _json(200, session.public_state())
        _set_cookie(response, session.session_id)
        return response

    @router.post("/actions")
    async def post_action(request: Request) -> JSONResponse:
        if not request.headers.get("content-type", "").startswith("application/json"):
            return _json(415, {"result": {"status": "rejected", "error": error("INVALID_REQUEST")}})
        raw = await request.body()
        try:
            if len(raw) > MAX_BODY_BYTES:
                raise ValueError("body too large")
            body = json.loads(raw)
        except ValueError:
            return _json(400, {"result": {"status": "rejected", "error": error("INVALID_REQUEST")}})
        with lock:
            session = current(request)
            if session is None:
                return _json(
                    409, {"result": {"status": "rejected", "error": error("SESSION_MISMATCH")}}
                )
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
