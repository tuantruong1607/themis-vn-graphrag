"""Episodic Memory: Tracks specific legal events, project assessment episodes, and case fact sheets."""

from __future__ import annotations

import contextlib
import json
import logging
import sqlite3
import time
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Any, Literal
from pydantic import BaseModel, Field

logger = logging.getLogger("app.memory.episodic")

DB_DIR = Path("data/sessions")
DB_PATH = DB_DIR / "themis_memory.db"


class LegalEpisode(BaseModel):
    """A specific event or project assessment episode."""

    episode_id: str = Field(default_factory=lambda: f"ep_{uuid.uuid4().hex[:10]}")
    session_id: str
    event_type: Literal["project_consultation", "compliance_audit", "penalty_inquiry", "general_qa"] = "project_consultation"
    title: str = "Đánh giá Nghĩa vụ Pháp lý Dự án"
    case_facts: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""
    legal_outcome: str = ""
    timestamp: float = Field(default_factory=time.time)


class EpisodicMemory:
    """Episodic memory storing concrete cases, temporal events, and project parameter snapshots."""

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
                CREATE TABLE IF NOT EXISTS episodic_events (
                    episode_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    case_facts_json TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    legal_outcome TEXT NOT NULL,
                    timestamp REAL NOT NULL
                )
                """
            )
            conn.commit()

    def record_episode(self, episode: LegalEpisode) -> str:
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO episodic_events
                (episode_id, session_id, event_type, title, case_facts_json, summary, legal_outcome, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    episode.episode_id,
                    episode.session_id,
                    episode.event_type,
                    episode.title,
                    json.dumps(episode.case_facts, ensure_ascii=False),
                    episode.summary,
                    episode.legal_outcome,
                    episode.timestamp,
                ),
            )
            conn.commit()
        logger.info("EpisodicMemory: recorded episode '%s' (session: %s)", episode.title, episode.session_id)
        return episode.episode_id

    def get_session_episodes(self, session_id: str) -> list[LegalEpisode]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM episodic_events WHERE session_id = ? ORDER BY timestamp ASC",
                (session_id,),
            ).fetchall()
            return [
                LegalEpisode(
                    episode_id=r["episode_id"],
                    session_id=r["session_id"],
                    event_type=r["event_type"],
                    title=r["title"],
                    case_facts=json.loads(r["case_facts_json"] or "{}"),
                    summary=r["summary"],
                    legal_outcome=r["legal_outcome"],
                    timestamp=r["timestamp"],
                )
                for r in rows
            ]

    def get_latest_case_facts(self, session_id: str) -> dict[str, Any]:
        """Retrieve the most recent case facts recorded for this session."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT case_facts_json FROM episodic_events WHERE session_id = ? ORDER BY timestamp DESC LIMIT 1",
                (session_id,),
            ).fetchone()
            if row:
                return json.loads(row["case_facts_json"] or "{}")
            return {}
