"""SQLite-backed session and conversation checkpointer with explicit connection closing."""

from __future__ import annotations

import contextlib
import json
import logging
import sqlite3
import time
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Any

logger = logging.getLogger("app.memory.checkpointer")

DB_DIR = Path("data/sessions")
DB_PATH = DB_DIR / "themis_memory.db"


class SessionStore:
    """Manages multi-turn conversation sessions and message history in SQLite."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    @contextlib.contextmanager
    def _get_conn(self) -> Generator[sqlite3.Connection, None, None]:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    category TEXT DEFAULT 'Luật Bảo vệ môi trường',
                    fact_sheet_json TEXT DEFAULT '{}',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations_json TEXT DEFAULT '[]',
                    retrieval_json TEXT DEFAULT '{}',
                    created_at REAL NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()

    def create_session(self, title: str, category: str = "Luật Bảo vệ môi trường", session_id: str | None = None) -> str:
        sid = session_id or f"sess_{uuid.uuid4().hex[:10]}"
        now = time.time()
        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO sessions (id, title, category, fact_sheet_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (sid, title, category, "{}", now, now),
            )
            conn.commit()
        logger.info("Created session: %s ('%s')", sid, title)
        return sid

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                """
                SELECT s.id, s.title, s.category, s.fact_sheet_json, s.created_at, s.updated_at,
                       COUNT(m.id) as message_count
                FROM sessions s
                LEFT JOIN messages m ON s.id = m.session_id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "title": r["title"],
                    "category": r["category"],
                    "fact_sheet": json.loads(r["fact_sheet_json"] or "{}"),
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                    "message_count": r["message_count"],
                }
                for r in rows
            ]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "title": row["title"],
                "category": row["category"],
                "fact_sheet": json.loads(row["fact_sheet_json"] or "{}"),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }

    def update_fact_sheet(self, session_id: str, fact_sheet_dict: dict[str, Any]) -> None:
        now = time.time()
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE sessions SET fact_sheet_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(fact_sheet_dict, ensure_ascii=False), now, session_id),
            )
            conn.commit()

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        citations: list[dict[str, Any]] | None = None,
        retrieval: dict[str, Any] | None = None,
    ) -> str:
        mid = f"msg_{uuid.uuid4().hex[:12]}"
        now = time.time()
        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO messages (id, session_id, role, content, citations_json, retrieval_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    mid,
                    session_id,
                    role,
                    content,
                    json.dumps(citations or [], ensure_ascii=False),
                    json.dumps(retrieval or {}, ensure_ascii=False),
                    now,
                ),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
            conn.commit()
        return mid

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "session_id": r["session_id"],
                    "role": r["role"],
                    "content": r["content"],
                    "citations": json.loads(r["citations_json"] or "[]"),
                    "retrieval": json.loads(r["retrieval_json"] or "{}"),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def delete_session(self, session_id: str) -> bool:
        with self._get_conn() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            res = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
            return res.rowcount > 0


# Global instance
_SESSION_STORE = None


def get_session_store() -> SessionStore:
    global _SESSION_STORE
    if _SESSION_STORE is None:
        _SESSION_STORE = SessionStore()
    return _SESSION_STORE
