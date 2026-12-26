"""Semantic Memory: General legal concepts, term definitions, and verified QA embedding cache."""

from __future__ import annotations

import contextlib
import json
import logging
import sqlite3
import time
from collections.abc import Generator
from pathlib import Path
from typing import Any

import numpy as np

from app.core.embeddings import EmbeddingsClient
from app.schemas import CitationItem, QueryResponse

logger = logging.getLogger("app.memory.semantic")

CACHE_DIR = Path("data/cache")
CACHE_DB_PATH = CACHE_DIR / "semantic_qa_cache.db"
SIMILARITY_THRESHOLD = 0.96


class SemanticMemory:
    """Stores generalized legal concepts and verified QA pairs using embedding cosine similarity."""

    def __init__(self, db_path: Path = CACHE_DB_PATH, embedding_client: Any | None = None):
        self.db_path = db_path
        self.embedder = embedding_client or EmbeddingsClient()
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
                CREATE TABLE IF NOT EXISTS semantic_qa_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    normalized_question TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    retrieval_json TEXT NOT NULL,
                    hit_count INTEGER DEFAULT 1,
                    created_at REAL NOT NULL,
                    cache_key TEXT
                )
                """
            )
            # Rows written before cache_key existed keep NULL and are never served.
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(semantic_qa_cache)")}
            if "cache_key" not in columns:
                conn.execute("ALTER TABLE semantic_qa_cache ADD COLUMN cache_key TEXT")
            conn.commit()

    def lookup(self, normalized_question: str, cache_key: str) -> QueryResponse | None:
        """Find an answer cached under the same key with cosine similarity >= 0.96."""
        query_vec = np.array(self.embedder.embed_query(normalized_question), dtype=np.float32)
        norm_q = np.linalg.norm(query_vec)
        if norm_q == 0:
            return None

        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM semantic_qa_cache WHERE cache_key = ?", (cache_key,)
            ).fetchall()
            if not rows:
                return None

            best_sim = -1.0
            best_row = None

            for r in rows:
                cached_vec = np.array(json.loads(r["embedding_json"]), dtype=np.float32)
                norm_c = np.linalg.norm(cached_vec)
                if norm_c == 0:
                    continue
                sim = float(np.dot(query_vec, cached_vec) / (norm_q * norm_c))
                if sim > best_sim:
                    best_sim = sim
                    best_row = r

            if best_row and best_sim >= SIMILARITY_THRESHOLD:
                logger.info(
                    "SemanticMemory: cache HIT (sim=%.4f): '%s' -> '%s'",
                    best_sim,
                    normalized_question,
                    best_row["normalized_question"],
                )
                conn.execute(
                    "UPDATE semantic_qa_cache SET hit_count = hit_count + 1 WHERE id = ?",
                    (best_row["id"],),
                )
                conn.commit()

                citations_data = json.loads(best_row["citations_json"])
                retrieval_data = json.loads(best_row["retrieval_json"])
                retrieval_data["cached"] = True
                retrieval_data["cache_similarity"] = round(best_sim, 4)

                return QueryResponse(
                    answer=best_row["answer"],
                    citations=[CitationItem(**c) for c in citations_data],
                    retrieval=retrieval_data,
                    abstained=False,
                    request_id=f"cache_{best_row['id']}",
                )

        return None

    def store_verified_qa(
        self,
        normalized_question: str,
        answer: str,
        citations: list[CitationItem] | list[dict[str, Any]],
        retrieval: dict[str, Any],
        cache_key: str,
    ) -> None:
        """Store a verified QA pair into semantic memory cache."""
        try:
            query_vec = self.embedder.embed_query(normalized_question)
            now = time.time()
            cit_list = [c.model_dump() if hasattr(c, "model_dump") else c for c in citations]

            with self._get_conn() as conn:
                conn.execute(
                    """
                    INSERT INTO semantic_qa_cache (normalized_question, embedding_json, answer, citations_json, retrieval_json, created_at, cache_key)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        normalized_question,
                        json.dumps(query_vec),
                        answer,
                        json.dumps(cit_list, ensure_ascii=False),
                        json.dumps(retrieval, ensure_ascii=False),
                        now,
                        cache_key,
                    ),
                )
                conn.commit()
            logger.info("SemanticMemory: stored verified QA pair: '%s'", normalized_question)
        except Exception as e:
            logger.warning("SemanticMemory: failed to store QA pair: %s", e)

    def get_cache_stats(self) -> dict[str, int]:
        """Return cache counts without exposing the storage connection."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT count(*) AS total_entries, sum(hit_count) AS total_hits FROM semantic_qa_cache"
            ).fetchone()
        return {
            "total_cached_pairs": row["total_entries"] if row else 0,
            "total_cache_hits": row["total_hits"] if row and row["total_hits"] else 0,
        }
