"""게임 서버 진입점.

실행: `uv run --project game/server python -m app.main` (작업 디렉터리 game/server)
환경변수 `GAME_DB_PATH`(기본 game/server/data/game.sqlite3), `HOST`, `PORT`.
`GAME_MOCK_RESPONDER=1`이면 화면 확인용 고정 면담 응답과 마지막 대사를 쓴다(#10·#39 연결 전).
`http://HOST:PORT/`에서 `game/client`의 화면 목업을 함께 제공한다.
"""

import os
from pathlib import Path

from app.api.routes import NpcInitializer, create_router
from app.game.case_data import load_case
from app.game.ending import EndingReactor
from app.game.mock_responder import mock_ending_reactor, mock_responder
from app.game.session import Responder
from app.game.store import SessionStore
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "game.sqlite3"
CLIENT_DIR = Path(__file__).resolve().parents[2] / "client"


def create_app(
    db_path: str | Path | None = None,
    responder: Responder | None = None,
    client_dir: Path | None = CLIENT_DIR,
    npc_initializer: NpcInitializer | None = None,
    ending_reactor: EndingReactor | None = None,
) -> FastAPI:
    case = load_case("case-01")
    store = SessionStore(db_path or os.environ.get("GAME_DB_PATH", DEFAULT_DB_PATH))
    app = FastAPI(title="무연리 게임 서버")
    app.include_router(create_router(case, store, responder, npc_initializer, ending_reactor))
    # API 경로를 먼저 등록하고 나머지 경로에서 화면 파일만 제공한다. 서버 데이터는 포함하지 않는다.
    if client_dir is not None and client_dir.is_dir():
        app.mount("/", StaticFiles(directory=client_dir, html=True), name="client")
    app.state.store = store
    return app


if __name__ == "__main__":
    import uvicorn

    use_mock = os.environ.get("GAME_MOCK_RESPONDER") == "1"
    uvicorn.run(
        create_app(
            responder=mock_responder if use_mock else None,
            ending_reactor=mock_ending_reactor if use_mock else None,
        ),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )
