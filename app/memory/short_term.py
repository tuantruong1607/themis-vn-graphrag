"""Short-Term Memory: Handles conversation context, sliding turn buffer, and thread state."""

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

logger = logging.getLogger("app.memory.short_term")

DB_DIR = Path("data/sessions")
DB_PATH = DB_DIR / "themis_memory.db"


class ShortTermMemory:
    """Short-term conversational buffer managing active sessions and recent message turns."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    @contextlib.contextmanager
    def _get_conn(self) -> Generator[sqlite3.Connection, None, None]:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._get_conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS short_term_sessions (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    category TEXT DEFAULT 'Luật Bảo vệ môi trường',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS short_term_messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations_json TEXT DEFAULT '[]',
                    retrieval_json TEXT DEFAULT '{}',
                    created_at REAL NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES short_term_sessions (session_id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()

    def create_session(self, title: str, category: str = "Luật Bảo vệ môi trường", session_id: str | None = None) -> str:
        sid = session_id or f"sess_{uuid.uuid4().hex[:10]}"
        now = time.time()
        with self._get_conn() as conn:
            conn.execute(
                "INSERT INTO short_term_sessions (session_id, title, category, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (sid, title, category, now, now),
            )
            conn.commit()
        logger.info("ShortTermMemory: created session '%s' (id: %s)", title, sid)
        return sid

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                """
                SELECT s.session_id, s.title, s.category, s.created_at, s.updated_at,
                       COUNT(m.id) as message_count
                FROM short_term_sessions s
                LEFT JOIN short_term_messages m ON s.session_id = m.session_id
                GROUP BY s.session_id
                ORDER BY s.updated_at DESC
                """
            ).fetchall()
            return [
                {
                    "session_id": r["session_id"],
                    "title": r["title"],
                    "category": r["category"],
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                    "message_count": r["message_count"],
                }
                for r in rows
            ]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Return one session and its message count, or ``None`` when absent."""
        with self._get_conn() as conn:
            row = conn.execute(
                """
                SELECT s.session_id, s.title, s.category, s.created_at, s.updated_at,
                       COUNT(m.id) AS message_count
                FROM short_term_sessions s
                LEFT JOIN short_term_messages m ON s.session_id = m.session_id
                WHERE s.session_id = ?
                GROUP BY s.session_id
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            return {
                "session_id": row["session_id"],
                "title": row["title"],
                "category": row["category"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "message_count": row["message_count"],
            }

    def session_exists(self, session_id: str) -> bool:
        """Check whether a session exists without creating it implicitly."""
        return self.get_session(session_id) is not None

    def add_turn(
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
            exists = conn.execute(
                "SELECT 1 FROM short_term_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if exists is None:
                raise KeyError(f"Unknown session_id: {session_id}")
            conn.execute(
                """
                INSERT INTO short_term_messages (id, session_id, role, content, citations_json, retrieval_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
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
                "UPDATE short_term_sessions SET updated_at = ? WHERE session_id = ?",
                (now, session_id),
            )
            conn.commit()
        return mid

    def get_recent_history(self, session_id: str, max_turns: int = 6) -> str:
        """Format the last K turns into a dialogue string for coreference rewriting."""
        with self._get_conn() as conn:
            rows = conn.execute(
                """
                SELECT role, content FROM short_term_messages
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (session_id, max_turns),
            ).fetchall()
            if not rows:
                return ""
            # Reverse to maintain chronological order
            ordered = reversed(rows)
            return "\n".join(
                [f"{'Người dùng' if r['role'] == 'user' else 'Themis'}: {r['content']}" for r in ordered]
            )

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM short_term_messages WHERE session_id = ? ORDER BY created_at ASC",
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
            conn.execute("DELETE FROM short_term_messages WHERE session_id = ?", (session_id,))
            res = conn.execute("DELETE FROM short_term_sessions WHERE session_id = ?", (session_id,))
            conn.commit()
            return res.rowcount > 0
