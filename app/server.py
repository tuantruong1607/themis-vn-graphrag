"""FastAPI backend application serving VietLegal GraphRAG API with 4-tier Memory Subsystem."""

from __future__ import annotations

import json
import logging
import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.config import get_settings
from app.core.neo4j_client import Neo4jClient
from app.memory.long_term import UserComplianceProfile
from app.memory.semantic import SIMILARITY_THRESHOLD
from app.memory.manager import get_memory_manager
from app.schemas import EvidenceDetailResponse, QueryResponse
from app.workflow import run_workflow

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("app.server")

app = FastAPI(
    title="Themis VietLegal GraphRAG API",
    version="1.0.0",
    description="High-precision Vietnamese Legal QA with Knowledge Graph & 4-Tier Memory (Short, Long, Episodic, Semantic)",
)

# Enable CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: str = ""
    user_id: str = "default_user"
    chat_history: str = ""
    retrieval_mode: str = "vector"
    top_k: int = Field(default=5, ge=1, le=10)
    use_cache: bool = True


class CreateSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: str = "Luật Bảo vệ môi trường"
    session_id: str | None = None


@lru_cache(maxsize=1)
def _get_evidence_registry() -> dict[str, dict[str, Any]]:
    """Load curated evidence/provenance generated from the corpus manifest."""
    path = Path("data/processed/hierarchical_chunks.json")
    if not path.exists():
        logger.error("Curated evidence registry is missing: %s", path)
        return {}
    with open(path, encoding="utf-8") as f:
        items: list[dict[str, Any]] = json.load(f)
    return {str(item["evidence_id"]): item for item in items}


@app.get("/api/health")
def get_health() -> dict[str, Any]:
    """Check Neo4j database health and graph statistics."""
    try:
        client = Neo4jClient(settings=get_settings())
        nodes_stat = client.execute_query(
            "CALL { MATCH (c:Chunk) "
            "WHERE size(coalesce(c.source_row_ids, [])) > 0 "
            "AND all(row_id IN c.source_row_ids WHERE row_id < $corpus_record_end) "
            "RETURN count(c) AS chunks } "
            "CALL { MATCH (c:Chunk)-[:MENTIONS]->(e:LegalEntity) "
            "WHERE size(coalesce(c.source_row_ids, [])) > 0 "
            "AND all(row_id IN c.source_row_ids WHERE row_id < $corpus_record_end) "
            "RETURN count(DISTINCT e) AS entities } "
            "CALL { MATCH (c:Chunk)-[r:MENTIONS]->() "
            "WHERE size(coalesce(c.source_row_ids, [])) > 0 "
            "AND all(row_id IN c.source_row_ids WHERE row_id < $corpus_record_end) "
            "RETURN count(r) AS mentions } "
            "CALL { MATCH (c:Chunk)-[:MENTIONS]->(e)-[r:REQUIRES|PERMITS|PROHIBITS|EXCEPTION_TO|RELATED_TO]->() "
            "WHERE size(coalesce(c.source_row_ids, [])) > 0 "
            "AND all(row_id IN c.source_row_ids WHERE row_id < $corpus_record_end) "
            "RETURN count(DISTINCT r) AS graph_rels } "
            "RETURN chunks, entities, mentions, graph_rels",
            {"corpus_record_end": get_settings().corpus_record_end_exclusive},
        )
        data = nodes_stat[0] if nodes_stat else {}
        return {
            "status": "healthy",
            "neo4j_uri": get_settings().neo4j_uri,
            "chunks_count": data.get("chunks", 0),
            "entities_count": data.get("entities", 0),
            "mentions_count": data.get("mentions", 0),
            "graph_relationships_count": data.get("graph_rels", 0),
            "vector_index": "chunk_embedding_vector",
        }
    except Exception as e:
        logger.exception("Health check failed: %s", e)
        return {
            "status": "degraded",
            "error": str(e),
        }


@app.post("/api/query", response_model=QueryResponse)
def execute_query(req: AskRequest) -> QueryResponse:
    """Execute full LangGraph legal QA workflow with 4-tier memory."""
    if req.session_id:
        mem = get_memory_manager()
        if not mem.short_term.session_exists(req.session_id):
            raise HTTPException(status_code=404, detail="Session not found")
    try:
        res = run_workflow(
            question=req.question,
            session_id=req.session_id,
            user_id=req.user_id,
            chat_history=req.chat_history,
            retrieval_mode=req.retrieval_mode,
            top_k=req.top_k,
            use_cache=req.use_cache,
        )
        return res
    except Exception as e:
        logger.exception("Error executing query workflow: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/evidence/{evidence_id}", response_model=EvidenceDetailResponse)
def get_evidence(evidence_id: str) -> EvidenceDetailResponse:
    """Return canonical evidence content and graph provenance for one hash."""
    if not evidence_id.startswith("sha256:") or len(evidence_id) != 71:
        raise HTTPException(status_code=404, detail="Evidence not found")
    curated = _get_evidence_registry().get(evidence_id)
    if curated is None:
        raise HTTPException(status_code=404, detail="Evidence not found in active corpus")

    query = """
    MATCH (c:Chunk {evidence_id: $evidence_id})
    WHERE size(coalesce(c.source_row_ids, [])) > 0
      AND all(row_id IN c.source_row_ids WHERE row_id < $corpus_record_end)
    OPTIONAL MATCH (c)-[:CHILD_OF]->(p:ParentChunk)
    OPTIONAL MATCH (ch:Chapter)-[:CONTAINS_ARTICLE]->(p)
    OPTIONAL MATCH (l:Law)-[:HAS_CHAPTER|HAS_ARTICLE]->(scope)
    WHERE scope = ch OR scope = p
    OPTIONAL MATCH (c)-[:MENTIONS]->(e:LegalEntity)
    OPTIONAL MATCH (e)-[r:PERMITS|PROHIBITS|REQUIRES|EXCEPTION_TO|RELATED_TO]->(target)
    WITH c, p, ch, l,
         collect(DISTINCT e.name) AS raw_entities,
         collect(DISTINCT CASE
             WHEN r IS NOT NULL AND target IS NOT NULL
             THEN type(r) + ': ' + coalesce(e.name, '') + ' -> ' + coalesce(target.name, '')
             ELSE null END) AS raw_relationships
    RETURN c.evidence_id AS evidence_id,
           coalesce(c.raw_content, c.content) AS content,
           c.source_row_ids AS source_row_ids,
           coalesce(c.law_id, l.law_id) AS law_id,
           coalesce(c.law_name, l.name) AS law_name,
           coalesce(c.document_number, l.document_number) AS document_number,
           coalesce(c.official_source_url, l.official_source_url) AS official_source_url,
           coalesce(c.metadata_status, 'unclassified') AS metadata_status,
           coalesce(c.chapter_number, ch.number) AS chapter_number,
           coalesce(c.chapter_title, ch.title) AS chapter_title,
           coalesce(c.article_number, p.article_number) AS article_number,
           coalesce(c.article_title, p.title) AS article_title,
           c.clause_number AS clause_number,
           [x IN raw_entities WHERE x IS NOT NULL] AS entities,
           [x IN raw_relationships WHERE x IS NOT NULL] AS relationships
    """
    try:
        with Neo4jClient(settings=get_settings()) as client:
            rows = client.execute_query(
                query,
                {
                    "evidence_id": evidence_id,
                    "corpus_record_end": get_settings().corpus_record_end_exclusive,
                },
            )
    except Exception as exc:
        logger.exception("Evidence lookup failed for %s: %s", evidence_id, exc)
        raise HTTPException(status_code=503, detail="Evidence store unavailable") from exc

    if not rows:
        raise HTTPException(status_code=404, detail="Evidence not found")
    row = rows[0]
    return EvidenceDetailResponse(
        evidence_id=evidence_id,
        content=curated.get("raw_content") or row.get("content") or "",
        score=0.0,
        source_row_ids=list(curated.get("source_row_ids") or []),
        entities=list(row.get("entities") or []),
        relationships=list(row.get("relationships") or []),
        law_id=curated.get("law_id"),
        law_name=curated.get("law_name"),
        document_number=curated.get("document_number"),
        official_source_url=curated.get("official_source_url"),
        metadata_status=curated.get("metadata_status") or "unclassified",
        chapter_number=(
            str(curated["chapter_number"]) if curated.get("chapter_number") else None
        ),
        chapter_title=curated.get("chapter_title"),
        article_number=curated.get("article_number"),
        article_title=curated.get("article_title"),
        clause_number=curated.get("clause_number"),
    )


# ==============================================================================
# 🧠 4-Tier Memory REST API Endpoints
# ==============================================================================

# --- 1. Short-Term Memory ---


@app.get("/api/memory/short-term/sessions")
@app.get("/api/sessions")
def list_short_term_sessions() -> list[dict[str, Any]]:
    """List active short-term conversational sessions."""
    mem = get_memory_manager()
    return mem.short_term.list_sessions()


@app.post("/api/memory/short-term/sessions")
@app.post("/api/sessions")
def create_short_term_session(req: CreateSessionRequest) -> dict[str, Any]:
    """Create a new short-term conversation session."""
    mem = get_memory_manager()
    try:
        sid = mem.short_term.create_session(
            title=req.title,
            category=req.category,
            session_id=req.session_id,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Session ID already exists") from exc
    return {"session_id": sid, "title": req.title, "category": req.category}


@app.get("/api/memory/short-term/sessions/{session_id}")
@app.get("/api/sessions/{session_id}")
def get_short_term_session(session_id: str) -> dict[str, Any]:
    """Get message history and latest episodic case facts for a session."""
    mem = get_memory_manager()
    session = mem.short_term.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    msgs = mem.short_term.get_messages(session_id)
    facts = mem.episodic.get_latest_case_facts(session_id)
    return {
        **session,
        "messages": msgs,
        "fact_sheet": facts,
    }


@app.delete("/api/memory/short-term/sessions/{session_id}")
@app.delete("/api/sessions/{session_id}")
def delete_short_term_session(session_id: str) -> dict[str, Any]:
    """Delete a session from short-term memory."""
    mem = get_memory_manager()
    ok = mem.short_term.delete_session(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "deleted", "session_id": session_id}


# --- 2. Long-Term Memory ---


@app.get("/api/memory/long-term/profile")
def get_long_term_profile(user_id: str = "default_user") -> UserComplianceProfile:
    """Retrieve long-term user/organization compliance profile."""
    mem = get_memory_manager()
    return mem.long_term.get_profile(user_id)


@app.post("/api/memory/long-term/profile")
def update_long_term_profile(profile: UserComplianceProfile) -> dict[str, Any]:
    """Save long-term user/organization compliance profile."""
    mem = get_memory_manager()
    mem.long_term.save_profile(profile)
    return {"status": "saved", "user_id": profile.user_id}


@app.get("/api/memory/long-term/cases")
def list_archived_cases(user_id: str = "default_user") -> list[dict[str, Any]]:
    """List permanent archived legal cases."""
    mem = get_memory_manager()
    return mem.long_term.list_archived_cases(user_id)


# --- 3. Episodic Memory ---


@app.get("/api/memory/episodic/{session_id}")
def get_episodic_events(session_id: str) -> list[dict[str, Any]]:
    """Retrieve recorded episodic legal events for a specific session."""
    mem = get_memory_manager()
    episodes = mem.episodic.get_session_episodes(session_id)
    return [ep.model_dump() for ep in episodes]


# --- 4. Semantic Memory ---


@app.get("/api/memory/semantic/stats")
def get_semantic_memory_stats() -> dict[str, Any]:
    """Retrieve statistics of the semantic verified QA cache."""
    mem = get_memory_manager()
    return {
        **mem.semantic.get_cache_stats(),
        "similarity_threshold": SIMILARITY_THRESHOLD,
    }

@app.get("/api/benchmark")
def get_benchmark_report() -> dict[str, Any]:
    """Return the golden set benchmark summary."""
    report_file = Path("evaluation/reports/retrieval_baseline_raw.json")
    if not report_file.exists():
        raise HTTPException(status_code=404, detail="Benchmark report not found.")
    with open(report_file, encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.server:app", host="0.0.0.0", port=8000, reload=True)
