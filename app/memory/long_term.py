"""Long-Term Memory: Manages user profiles, organization compliance policies, and permanent preferences."""

from __future__ import annotations

import contextlib
import json
import logging
import sqlite3
import time
from collections.abc import Generator
from pathlib import Path
from typing import Any
from pydantic import BaseModel, Field

logger = logging.getLogger("app.memory.long_term")

DB_DIR = Path("data/sessions")
DB_PATH = DB_DIR / "themis_memory.db"


class UserComplianceProfile(BaseModel):
    """Permanent compliance profile and preferences for an organization or user."""

    user_id: str = "default_user"
    organization_name: str = "Doanh nghiệp Mẫu"
    primary_domain: str = "Luật Bảo vệ môi trường 2020"
    applicable_standards: list[str] = Field(default_factory=lambda: ["QCVN 40:2011/BTNMT", "ISO 14001:2015"])
    preferred_retrieval_mode: str = "vector_cypher"
    auto_abstention_strictness: float = 0.82
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)


class LongTermMemory:
    """Long-term memory storing persistent user profiles, policies, and domain preferences."""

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
                CREATE TABLE IF NOT EXISTS long_term_profiles (
                    user_id TEXT PRIMARY KEY,
                    organization_name TEXT NOT NULL,
                    primary_domain TEXT NOT NULL,
                    profile_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS long_term_archived_cases (
                    case_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    key_conclusions TEXT NOT NULL,
                    archived_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    def get_profile(self, user_id: str = "default_user") -> UserComplianceProfile:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT profile_json FROM long_term_profiles WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if not row:
                default_prof = UserComplianceProfile(user_id=user_id)
                self.save_profile(default_prof)
                return default_prof
            return UserComplianceProfile(**json.loads(row["profile_json"]))

    def save_profile(self, profile: UserComplianceProfile) -> None:
        now = time.time()
        profile.updated_at = now
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO long_term_profiles (user_id, organization_name, primary_domain, profile_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    organization_name = excluded.organization_name,
                    primary_domain = excluded.primary_domain,
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at
                """,
                (
                    profile.user_id,
                    profile.organization_name,
                    profile.primary_domain,
                    profile.model_dump_json(),
                    now,
                ),
            )
            conn.commit()
        logger.info("LongTermMemory: saved profile for '%s'", profile.user_id)

    def archive_case(self, case_id: str, title: str, summary: str, key_conclusions: str, user_id: str = "default_user") -> None:
        now = time.time()
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO long_term_archived_cases (case_id, user_id, title, summary, key_conclusions, archived_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (case_id, user_id, title, summary, key_conclusions, now),
            )
            conn.commit()
        logger.info("LongTermMemory: archived case '%s' (%s)", title, case_id)

    def list_archived_cases(self, user_id: str = "default_user") -> list[dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM long_term_archived_cases WHERE user_id = ? ORDER BY archived_at DESC",
                (user_id,),
            ).fetchall()
            return [dict(r) for r in rows]
