"""게임 서버 진입점.

실행: `uv run --project game/server python -m app.main` (작업 디렉터리 game/server)
환경변수 `GAME_DB_PATH`(기본 game/server/data/game.sqlite3), `HOST`, `PORT`.
"""

import os
from pathlib import Path

from app.api.routes import create_router
from app.game.case_data import load_case
from app.game.session import Responder
from app.game.store import SessionStore
from fastapi import FastAPI

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "game.sqlite3"


def create_app(db_path: str | Path | None = None, responder: Responder | None = None) -> FastAPI:
    case = load_case("case-01")
    store = SessionStore(db_path or os.environ.get("GAME_DB_PATH", DEFAULT_DB_PATH))
    app = FastAPI(title="무연리 게임 서버")
    app.include_router(create_router(case, store, responder))
    app.state.store = store
    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        create_app(),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )
