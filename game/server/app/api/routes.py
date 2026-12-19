"""브라우저용 HTTP 라우트.

`GET/POST /api/session`, `POST /api/actions`와 `{result, state}` 응답은 #5 공통 계약 초안을 따른다.
브라우저 세션은 HttpOnly 쿠키로 식별하고, 요청 본문의 sessionId와 대조한다.

- `GET/POST /api/notebook`: 수첩 조회·기록(#6). 본문과 결과는 MCP `get_investigation_records`·
  `add_investigation_record`의 인자·`WriteReceipt`와 같다.
- 새 세션(#61 5-3): 새 세션을 비활성으로 저장하고, NPC 초기화(`npc_initializer`)가 같은
  `sessionId`·`caseId`·`caseVersion`으로 `initialized`를 확인하면 활성화한 뒤 이전 세션을 지운다.
  실패하면 기존 세션을 유지하고 503을 돌려준다. 다시 "새 조사"를 누르면 같은 비활성 세션으로 재시도한다.
  같은 이전 세션의 동시 요청은 활성 세션 하나로 모으고, 대체된 쿠키로 온 요청에는 대체한 세션을 돌려준다.
  NPC 호스트 연결(#16) 전에는 초기화 단계를 건너뛰고 저장·활성화 순서만 지킨다.
- `GET /api/relationships`: 수첩의 인물 관계(#13 3-14). 사건 데이터에 고정한 알려진 관계와, 조사관이 확보한
  증거·발췌나 승인된 공식 진술로 드러난 사실만 준다. NPC 내부 관계 상태는 넣지 않는다. 화면 전용이며 공통 계약
  `PublicSession`은 바꾸지 않는다.
- `GET /api/deduction`: 최종 추리 화면(#13)의 주장·선택지와 이미 내린 판정. 정답과 근거 조합은 넣지 않는다.
  제출은 `POST /api/actions`의 `submit_deduction`이다(#15).
- `POST /api/deduction/reactions`: 확정 판정 뒤 면담한 주민의 마지막 대사(#84). 본문은 `{sessionId}`다.
  처음 요청에서 반응기(#39 연결)를 부르고, 실패한 주민은 엔딩별 기본 대사로 바꿔 판정마다 한 번 저장한다.
  반응기는 쓰기 잠금 밖에서 부르고, 저장할 때 같은 판정에 먼저 저장된 대사가 있으면 그것을 돌려준다.
  같은 판정의 대사를 정하는 중에 온 동시 요청은 진행 중인 생성 결과를 함께 기다려 반응기를 다시 부르지 않는다.
  `GET /api/deduction`의 `reactions`는 저장된 대사이며, 아직 정하지 않았으면 null이다.
- `POST /api/actions`의 면담 응답(서버·계약 차이 1-4): 먼저 잠금 안에서 행동을 검증하고 면담 문맥만 만든다
  (저장하지 않는다). 응답기는 쓰기 잠금 밖에서 최대 `INTERVIEW_TIMEOUT_SECONDS`(#76 합의 5초) 기다린다.
  응답기가 코루틴을 돌려주면 그것도 기다린다. 다시 잠금 안에서 최신 세션으로 같은 행동을 검증하고,
  새로 만든 면담 문맥이 처음과 같을 때만(세션·`stateVersion`·장소·이전 면담·제시 증거·진술 후보) 응답을 적용한다.
  그사이 상태가 바뀌었거나 시간이 지나면 상태를 바꾸지 않는 `RESPONSE_UNAVAILABLE`(`not_sent`)이다.
"""

import asyncio
import json
import threading
import uuid
from collections.abc import Callable, Mapping
from typing import Any

from app.game.case_data import CaseDefinition
from app.game.ending import (
    EndingReactor,
    public_reactions,
    public_verdict,
    reaction_requests,
    settle_reactions,
)
from app.game.responder_call import (
    INTERVIEW_TIMEOUT_SECONDS,
    InterviewCapture,
    answer_for,
    ask_responder,
)
from app.game.session import GameSession, RecordRequestError, Responder, error
from app.game.store import SessionStore
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

COOKIE_NAME = "muyeon"
MAX_BODY_BYTES = 8192
STATUS_BY_ERROR = {
    "INVALID_REQUEST": 400,
    "SESSION_MISMATCH": 409,
    "REQUEST_CONFLICT": 409,
    "STALE_STATE": 409,
    "RESPONSE_UNAVAILABLE": 503,
}
NO_VERDICT = "최종 보고서를 제출한 뒤에 주민들의 마지막 대사를 들을 수 있습니다."
STATE_CHANGED_MESSAGE = (
    "응답을 기다리는 사이 조사 상태가 바뀌어 이번 면담은 기록하지 않았습니다. "
    "그사이 확보한 자료는 수첩에 반영되었으니 확인한 뒤 다시 시도해 주세요."
)
INITIALIZATION_FAILED = (
    "주민 상태를 준비하지 못했습니다. 기존 조사를 유지합니다. 다시 시도해 주세요."
)

# NPC 상태 호스트 초기화. 요청 {sessionId, caseId, caseVersion}을 받아 확인 응답을 돌려준다(#16 연결).
NpcInitializer = Callable[[dict[str, str]], Mapping[str, Any]]


def _json(status: int, body: dict[str, Any]) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={"Cache-Control": "no-store"})


def _set_cookie(response: JSONResponse, session_id: str) -> None:
    response.set_cookie(COOKIE_NAME, session_id, httponly=True, samesite="lax", path="/")


def create_router(
    case: CaseDefinition,
    store: SessionStore,
    responder: Responder | None = None,
    npc_initializer: NpcInitializer | None = None,
    ending_reactor: EndingReactor | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api")
    lock = threading.Lock()
    # 판정별로 진행 중인 마지막 대사 생성. 이벤트 루프 스레드에서만 읽고 쓴다.
    settling: dict[tuple[str, str], asyncio.Future[None]] = {}

    def current(request: Request) -> GameSession | None:
        session_id = request.cookies.get(COOKIE_NAME)
        return store.load(case, session_id) if session_id else None

    def initialized(session: GameSession) -> bool:
        """NPC 초기화 확인. 세 식별자가 모두 요청과 같고 상태가 initialized일 때만 성공이다."""
        if npc_initializer is None:
            return True
        request = {
            "sessionId": session.session_id,
            "caseId": case.case_id,
            "caseVersion": case.case_version,
        }
        try:
            response = npc_initializer(dict(request))
        except Exception:  # noqa: BLE001 - 호스트 장애·시간 초과는 활성화하지 않는 실패로 처리
            return False
        return (
            isinstance(response, Mapping)
            and response.get("status") == "initialized"
            and all(response.get(key) == value for key, value in request.items())
        )

    def start(cookie_id: str | None) -> GameSession | None:
        """새 세션을 비활성 저장 → 초기화 확인 → 활성화 → 이전 세션 삭제 순서로 연다.

        두 서비스에 걸친 트랜잭션은 쓰지 않는다. 초기화는 쓰기 잠금 밖에서 부르고, 활성화 직전에
        세션이 여전히 비활성인지, 이전 세션이 아직 활성인지 다시 확인한다. 같은 이전 세션의 "새 조사"가
        동시에 들어오면 같은 비활성 세션을 함께 쓰고, 이미 다른 요청이 대체를 마쳤으면 그 세션을
        돌려준다. 그래서 이전 세션 하나에서 활성 세션이 둘 생기지 않는다.
        쿠키의 세션이 활성이 아니고 대체 기록도 없으면 이전 세션 없이 새로 연다.
        실패하면 None을 돌려주고 기존 세션을 그대로 둔다.
        """
        with lock, store.exclusive():
            previous_id = cookie_id
            if previous_id is not None and not store.is_active(case, previous_id):
                # 쿠키의 세션이 이미 다른 "새 조사" 요청으로 대체됐으면 그 세션을 돌려준다.
                replaced = store.replacement(case, previous_id)
                if replaced is not None:
                    return replaced
                previous_id = None
            session = store.pending_replacement(case, previous_id) if previous_id else None
            if session is None:
                session = GameSession.new(case, uuid.uuid4().hex)
                store.save_inactive(session, previous_id)
        if not initialized(session):
            if previous_id is None:
                # 이어서 재시도할 이전 세션이 없으면 비활성 세션을 남기지 않는다.
                with lock, store.exclusive():
                    if store.is_pending(session.session_id):
                        store.delete(session.session_id)
            return None
        with lock, store.exclusive():
            if store.is_pending(session.session_id):
                if previous_id is not None and not store.is_active(case, previous_id):
                    # 다른 비활성 세션이 먼저 이전 세션을 대체했다. 이 세션은 활성화하지 않는다.
                    store.delete(session.session_id)
                    return store.replacement(case, previous_id)
                store.activate(session.session_id, previous_id)
                if previous_id is not None:
                    store.delete(previous_id)
            return store.load(case, session.session_id)

    def unavailable() -> JSONResponse:
        failure = {
            "status": "failed",
            "error": error("RESPONSE_UNAVAILABLE", INITIALIZATION_FAILED),
            "application": "not_sent",
        }
        return _json(503, {"result": failure})

    @router.get("/session")
    def get_session(request: Request) -> JSONResponse:
        """현재 세션을 복원한다. 쿠키가 없거나 복원할 수 없으면 새 세션을 시작한다."""
        with lock:
            session = current(request)
        if session is not None:
            return _json(200, session.public_state())
        session = start(request.cookies.get(COOKIE_NAME))
        if session is None:
            return unavailable()
        response = _json(200, session.public_state())
        _set_cookie(response, session.session_id)
        return response

    @router.post("/session")
    def reset_session(request: Request) -> JSONResponse:
        """새 조사: 같은 초기 조건으로 새 세션을 열고, 활성화한 뒤 이전 세션 기록을 지운다."""
        session = start(request.cookies.get(COOKIE_NAME))
        if session is None:
            return unavailable()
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

    @router.get("/relationships")
    def get_relationships(request: Request) -> JSONResponse:
        with lock:
            session = current(request)
            if session is None:
                return mismatch()
            return _json(200, {"relationships": session.relationship_views()})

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
                    "verdict": public_verdict(verdict) if verdict else None,
                    "ending": ending_text(verdict),
                    "reactions": public_reactions(verdict) if verdict else None,
                },
            )

    def ending_text(verdict: Mapping[str, Any] | None) -> dict[str, str] | None:
        if verdict is None:
            return None
        ending = case.deduction.endings[verdict["ending"]]
        return {"title": ending["title"], "text": ending["text"]}

    def reactions_body(verdict: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "verdictId": verdict["verdictId"],
            "reactionStatus": verdict["reactionStatus"],
            "reactions": public_reactions(verdict),
        }

    @router.post("/deduction/reactions")
    async def post_reactions(request: Request) -> JSONResponse:
        body, failure = await read_json(request)
        if failure is not None:
            return failure
        if not isinstance(body, dict) or set(body) != {"sessionId"}:
            return _json(400, {"result": {"status": "rejected", "error": error("INVALID_REQUEST")}})
        with lock:
            session = current(request)
            if session is None or body["sessionId"] != session.session_id:
                return mismatch()
            verdict = session.verdict
            if verdict is None:
                return _json(
                    403,
                    {"result": {"status": "rejected", "error": error("UNAVAILABLE", NO_VERDICT)}},
                )
            if "reactions" in verdict:
                return _json(200, reactions_body(verdict))
            requests = reaction_requests(
                case,
                session.session_id,
                verdict,
                session.public_state()["interviews"],
                session.interviewed_npc_ids(),
                session.official_statements(),
            )
            key = (session.session_id, verdict["verdictId"])
            pending = settling.get(key)
            if pending is None:
                pending = asyncio.ensure_future(settle_and_save(key, requests))
                settling[key] = pending
                pending.add_done_callback(lambda _: settling.pop(key, None))
        # 요청 하나가 끊겨도 생성·저장은 끝까지 진행해 함께 기다리던 요청이 결과를 받는다.
        await asyncio.shield(pending)
        with lock:
            session = current(request)
            if session is None or session.session_id != body["sessionId"]:
                return mismatch()
            return _json(200, reactions_body(session.verdict))

    async def settle_and_save(key: tuple[str, str], requests: list[dict[str, Any]]) -> None:
        """판정 하나의 마지막 대사를 정해 저장한다. 같은 판정의 동시 요청은 이 작업 하나를 기다린다."""
        session_id, verdict_id = key
        # 반응기(모델 호출)는 시간이 걸리므로 잠금 밖, 이벤트 루프 밖에서 부른다.
        reactions, reaction_status = await run_in_threadpool(
            settle_reactions, case, requests, ending_reactor
        )
        with lock, store.exclusive():
            session = store.load(case, session_id)
            # 그사이 새 조사로 세션이 바뀌었으면 저장하지 않는다.
            if session is not None and session.record_ending_reactions(
                verdict_id, reactions, reaction_status
            ):
                store.save(session)

    @router.post("/actions")
    async def post_action(request: Request) -> JSONResponse:
        body, failure = await read_json(request)
        if failure is not None:
            return failure
        # 첫 검증에서는 문맥만 받아 두고 응답하지 않는다. 이 세션 객체는 저장하지 않는다.
        capture = InterviewCapture()

        with lock, store.exclusive():
            session = current(request)
            if session is None:
                return mismatch()
            result = session.act(body, capture if responder is not None else None)
            asked = capture.asked
            if asked is None:
                if result["status"] != "failed":
                    store.save(session)
                state = session.public_state()
        if asked is not None:
            reply = await ask_responder(responder, asked, INTERVIEW_TIMEOUT_SECONDS)
            with lock, store.exclusive():
                session = current(request)
                if session is None or session.session_id != asked["sessionId"]:
                    return mismatch()
                result = session.act(body, answer_for(asked, reply))
                if result["status"] != "failed":
                    store.save(session)
                elif session.state_version != asked["stateVersion"]:
                    # 기다리는 사이 다른 변화(주민의 자료 제공 등)가 이미 반영됐다. 이 면담은 반영하지 않았지만
                    # 변화는 남아 있으므로 실패 안내가 그 사실을 알려 준다.
                    result["error"] = error("RESPONSE_UNAVAILABLE", STATE_CHANGED_MESSAGE)
                state = session.public_state()
        if result["status"] == "accepted":
            status = 200
        else:
            status = STATUS_BY_ERROR.get(result["error"]["code"], 403)
        return _json(status, {"result": result, "state": state})

    return router
