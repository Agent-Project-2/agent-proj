"""Private durable state for one agent host."""

import json
import logging
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .contracts import ContractError, Record

logger = logging.getLogger(__name__)


class RuntimeStore:
    def __init__(self, path: Path):
        # The directory may contain NPC secrets and must be owned by the host.
        path.touch(mode=0o600, exist_ok=True)
        self._path = path
        with self._transaction() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS npc_checkpoint (
                    session TEXT PRIMARY KEY, payload TEXT NOT NULL, requests INTEGER DEFAULT 0
                )"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS model_budget (
                    id INTEGER PRIMARY KEY CHECK (id = 1), requests INTEGER NOT NULL
                )"""
            )
            db.execute(
                # Seed an existing database once from its recorded session attempts.
                """INSERT INTO model_budget (id, requests)
                   SELECT 1, (SELECT COALESCE(SUM(requests), 0) FROM npc_checkpoint)
                   WHERE NOT EXISTS (SELECT 1 FROM model_budget WHERE id = 1)"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS pending_write (
                    session TEXT, actor TEXT, request TEXT NOT NULL, next_lookup REAL NOT NULL,
                    cause TEXT, replan INTEGER NOT NULL,
                    PRIMARY KEY (session, actor)
                )"""
            )

    @contextmanager
    def _transaction(self):
        with closing(sqlite3.connect(self._path)) as db, db:
            yield db

    def initialize(self, session: str, value: Record) -> Record:
        with self._transaction() as db:
            db.execute(
                "INSERT OR IGNORE INTO npc_checkpoint(session, payload) VALUES (?, ?)",
                (session, json.dumps(value)),
            )
        return self.load(session)

    def load(self, session: str) -> Record:
        with self._transaction() as db:
            row = db.execute(
                "SELECT payload FROM npc_checkpoint WHERE session = ?", (session,)
            ).fetchone()
        if row is None:
            raise ContractError("SESSION_MISMATCH", "An initialized NPC session is required")
        return json.loads(row[0])

    def checkpoint(self, session: str, previous: Record, updated: Record) -> None:
        with self._transaction() as db:
            result = db.execute(
                "UPDATE npc_checkpoint SET payload = ? WHERE session = ? AND payload = ?",
                (json.dumps(updated), session, json.dumps(previous)),
            )
            if result.rowcount != 1:
                raise ContractError("STALE_STATE", "NPC checkpoint changed during consumption")

    def model_requests_used(self) -> int:
        with self._transaction() as db:
            return db.execute("SELECT requests FROM model_budget WHERE id = 1").fetchone()[0]

    def reserve_model_request(
        self, session: str, session_limit: int, server_limit: int | None = None
    ) -> str | None:
        """Return the budget denial reason, or commit one attempt to both counters."""
        with self._transaction() as db:
            db.execute("BEGIN IMMEDIATE")
            used = db.execute("SELECT requests FROM model_budget WHERE id = 1").fetchone()[0]
            if server_limit is not None and used >= server_limit:
                logger.info(
                    "npc.model_budget reason=server_budget used=%d limit=%d remaining=0",
                    used,
                    server_limit,
                )
                return "server_budget"
            result = db.execute(
                "UPDATE npc_checkpoint SET requests = requests + 1 WHERE session = ? AND requests < ?",
                (session, session_limit),
            )
            if result.rowcount != 1:
                return "session_budget"
            db.execute("UPDATE model_budget SET requests = requests + 1 WHERE id = 1")
        if server_limit is not None:
            logger.info(
                "npc.model_budget used=%d limit=%d remaining=%d",
                used + 1,
                server_limit,
                server_limit - used - 1,
            )
        return None

    def reserve_write(
        self,
        session: str,
        actor: str,
        request: str,
        next_lookup: float,
        cause: str | None,
        replan: bool,
    ) -> bool:
        with self._transaction() as db:
            row = db.execute(
                "INSERT OR IGNORE INTO pending_write VALUES (?, ?, ?, ?, ?, ?)",
                (session, actor, request, next_lookup, cause, replan),
            )
            return row.rowcount == 1

    def pending(self, session: str, actor: str) -> tuple[str, str | None, bool] | None:
        with self._transaction() as db:
            row = db.execute(
                "SELECT request, cause, replan FROM pending_write WHERE session = ? AND actor = ?",
                (session, actor),
            ).fetchone()
        return (row[0], row[1], bool(row[2])) if row else None

    def release_lookup(self, session: str, actor: str, request: str, now: float) -> None:
        with self._transaction() as db:
            db.execute(
                "UPDATE pending_write SET next_lookup = ? WHERE session = ? AND actor = ? AND request = ?",
                (now, session, actor, request),
            )

    def reserve_lookup(
        self, session: str, actor: str, request: str, now: float, interval: float
    ) -> bool:
        with self._transaction() as db:
            row = db.execute(
                """UPDATE pending_write SET next_lookup = ?
                   WHERE session = ? AND actor = ? AND request = ? AND next_lookup <= ?""",
                (now + interval, session, actor, request, now),
            )
            return row.rowcount == 1

    def settle_write(self, session: str, actor: str, request: str) -> None:
        with self._transaction() as db:
            db.execute(
                "DELETE FROM pending_write WHERE session = ? AND actor = ? AND request = ?",
                (session, actor, request),
            )
