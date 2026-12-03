"""SQLite 세션 저장소.

행동 하나의 상태 변경·이벤트·요청 결과(receipt)는 한 스냅샷으로 함께 저장되므로,
재접속해 복원한 뒤 같은 요청을 재전송해도 이벤트가 두 번 반영되지 않는다.
"""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from app.game.case_data import CaseDefinition
from app.game.session import GameSession, SnapshotError

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    case_version TEXT NOT NULL,
    snapshot TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""


class SessionStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        # FastAPI 동기 라우트는 스레드 풀에서 실행되므로 연결을 공유하고 호출 측 잠금으로 직렬화한다.
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.execute(SCHEMA)
        self._db.commit()

    def save(self, session: GameSession) -> None:
        snapshot = session.to_snapshot()
        with self._db:
            self._db.execute(
                "INSERT INTO sessions (session_id, case_id, case_version, snapshot, updated_at) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(session_id) DO UPDATE SET snapshot = excluded.snapshot, "
                "case_version = excluded.case_version, updated_at = excluded.updated_at",
                (
                    session.session_id,
                    snapshot["caseId"],
                    snapshot["caseVersion"],
                    json.dumps(snapshot, ensure_ascii=False),
                    datetime.now(UTC).isoformat(),
                ),
            )

    def load(self, case: CaseDefinition, session_id: str) -> GameSession | None:
        """저장본이 없거나 현재 사건·저장 형식과 맞지 않으면 None을 돌려준다."""
        with closing(self._db.cursor()) as cursor:
            row = cursor.execute(
                "SELECT snapshot FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
        if row is None:
            return None
        try:
            return GameSession.from_snapshot(case, json.loads(row[0]))
        except (SnapshotError, KeyError, ValueError):
            return None

    def delete(self, session_id: str) -> None:
        with self._db:
            self._db.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))

    def close(self) -> None:
        self._db.close()
