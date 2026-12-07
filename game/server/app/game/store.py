"""SQLite 세션 저장소.

행동 하나의 상태 변경·이벤트·요청 결과(receipt)는 한 스냅샷으로 함께 저장되므로,
재접속해 복원한 뒤 같은 요청을 재전송해도 이벤트가 두 번 반영되지 않는다.

새 조사(#61 5-3)는 새 세션을 먼저 **비활성**으로 저장하고(`pending_sessions`에 행이 있으면 비활성),
NPC 초기화 확인 뒤 활성화한 다음 이전 세션을 지운다. 비활성 세션은 `load()`로 불러지지 않으므로
HTTP·MCP 어느 쪽에서도 행동이 적용되지 않는다.

HTTP 서버와 MCP 서버(#12)는 서로 다른 프로세스에서 같은 파일을 쓴다. 쓰기는 `exclusive()` 안에서
불러오기·적용·저장을 한 트랜잭션으로 묶어, 다른 프로세스의 갱신을 덮어쓰지 않게 한다.
"""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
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
# 활성화 전의 새 세션. replaces는 활성화되면 지울 이전 세션 ID다(없으면 NULL).
PENDING_SCHEMA = """
CREATE TABLE IF NOT EXISTS pending_sessions (
    session_id TEXT PRIMARY KEY,
    replaces TEXT,
    created_at TEXT NOT NULL
)
"""
# 활성화로 이전 세션을 대체한 기록. 같은 이전 세션의 "새 조사"가 동시에 들어와 늦게 처리된 요청은
# 새 세션을 또 만들지 않고 이 기록의 세션을 돌려받는다. 대체한 세션이 지워지면 함께 지운다.
REPLACEMENT_SCHEMA = """
CREATE TABLE IF NOT EXISTS session_replacements (
    previous_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL
)
"""


class SessionStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        # FastAPI 동기 라우트는 스레드 풀에서 실행되므로 연결을 공유하고 호출 측 잠금으로 직렬화한다.
        self._db = sqlite3.connect(self.path, check_same_thread=False, timeout=10)
        self._db.execute(SCHEMA)
        self._db.execute(PENDING_SCHEMA)
        self._db.execute(REPLACEMENT_SCHEMA)
        self._db.commit()

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        """쓰기 잠금을 먼저 잡는 트랜잭션. 다른 프로세스의 쓰기는 끝날 때까지 기다린다.

        처리 중 예외뿐 아니라 커밋 실패(다른 연결의 읽기 잠금으로 인한 `database is locked` 등)도
        롤백해, 트랜잭션이 열린 채 남아 같은 연결의 다음 요청까지 실패하지 않게 한다.
        """
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self._db.commit()
        except BaseException:
            self._db.rollback()
            raise

    def save(self, session: GameSession) -> None:
        snapshot = session.to_snapshot()
        if self._db.in_transaction:
            self._write(session, snapshot)
            return
        with self._db:
            self._write(session, snapshot)

    def _write(self, session: GameSession, snapshot: dict) -> None:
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

    def save_inactive(self, session: GameSession, replaces: str | None) -> None:
        """새 세션을 비활성으로 저장한다. 호출 측이 쓰기 트랜잭션(`exclusive()`)을 연다."""
        self._write(session, session.to_snapshot())
        self._db.execute(
            "INSERT INTO pending_sessions (session_id, replaces, created_at) VALUES (?, ?, ?)",
            (session.session_id, replaces, datetime.now(UTC).isoformat()),
        )

    def pending_replacement(self, case: CaseDefinition, replaces: str) -> GameSession | None:
        """같은 이전 세션을 바꾸려다 활성화하지 못한 비활성 세션. 재시도는 같은 세션 ID를 쓴다."""
        with closing(self._db.cursor()) as cursor:
            row = cursor.execute(
                "SELECT session_id FROM pending_sessions WHERE replaces = ? "
                "ORDER BY created_at DESC LIMIT 1",
                (replaces,),
            ).fetchone()
        return self._read(case, row[0]) if row else None

    def is_pending(self, session_id: str) -> bool:
        with closing(self._db.cursor()) as cursor:
            row = cursor.execute(
                "SELECT 1 FROM pending_sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
        return row is not None

    def is_active(self, case: CaseDefinition, session_id: str) -> bool:
        """현재 사건·저장 형식으로 불러올 수 있는 활성 세션인지 확인한다."""
        return self.load(case, session_id) is not None

    def activate(self, session_id: str, replaces: str | None) -> None:
        """비활성 표시를 지우고 이전 세션을 대체한 기록을 남긴다. 호출 측이 쓰기 트랜잭션을 연다."""
        self._db.execute("DELETE FROM pending_sessions WHERE session_id = ?", (session_id,))
        if replaces is not None:
            self._db.execute(
                "INSERT OR REPLACE INTO session_replacements (previous_id, session_id) "
                "VALUES (?, ?)",
                (replaces, session_id),
            )

    def replacement(self, case: CaseDefinition, previous_id: str) -> GameSession | None:
        """이전 세션을 대체해 활성화된 세션. 없거나 이미 지워졌으면 None."""
        with closing(self._db.cursor()) as cursor:
            row = cursor.execute(
                "SELECT session_id FROM session_replacements WHERE previous_id = ?",
                (previous_id,),
            ).fetchone()
        return self.load(case, row[0]) if row else None

    def load(self, case: CaseDefinition, session_id: str) -> GameSession | None:
        """활성 세션을 불러온다. 없거나 비활성이거나 현재 사건·저장 형식과 맞지 않으면 None."""
        if self.is_pending(session_id):
            return None
        return self._read(case, session_id)

    def _read(self, case: CaseDefinition, session_id: str) -> GameSession | None:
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
        if self._db.in_transaction:
            self._delete(session_id)
            return
        with self._db:
            self._delete(session_id)

    def _delete(self, session_id: str) -> None:
        self._db.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        self._db.execute("DELETE FROM pending_sessions WHERE session_id = ?", (session_id,))
        # 이전 세션을 지울 때는 그 세션을 대체한 기록(previous_id)을 남겨 늦은 요청이 찾게 한다.
        self._db.execute("DELETE FROM session_replacements WHERE session_id = ?", (session_id,))

    def close(self) -> None:
        self._db.close()
