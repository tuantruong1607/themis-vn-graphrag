"""Pydantic schemas and typed data models for VietLegal GraphRAG."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    """Normalized evidence item returned by retrievers."""

    evidence_id: str = Field(description="Deterministic SHA-256 evidence ID")
    content: str = Field(description="Full text content of the chunk")
    score: float = Field(default=0.0, description="Vector similarity or relevance score")
    source_row_ids: list[int] = Field(default_factory=list, description="Referencing dataset row indices")
    entities: list[str] = Field(default_factory=list, description="Associated legal entities")
    relationships: list[str] = Field(default_factory=list, description="Expanded graph relationship strings")


class EvidenceDetailResponse(EvidenceItem):
    """Evidence text plus provenance and verified hierarchy metadata."""

    law_id: str | None = None
    law_name: str | None = None
    document_number: str | None = None
    official_source_url: str | None = None
    metadata_status: Literal["verified_heading", "unclassified"] = "unclassified"
    chapter_number: str | None = None
    chapter_title: str | None = None
    article_number: int | None = None
    article_title: str | None = None
    clause_number: int | None = None


class RetrievalMetadata(BaseModel):
    """Metadata regarding the retrieval step execution."""

    method: str
    top_k: int
    latency_ms: int
    graph_hops: int = 0


class RetrievalResult(BaseModel):
    """Result object returned by any retriever conforming to the base protocol."""

    items: list[EvidenceItem] = Field(default_factory=list)
    metadata: RetrievalMetadata


class CitationItem(BaseModel):
    """Single cited evidence item attached to final response."""

    evidence_id: str
    quote: str = ""
    source: str = "NamSyntax/Vietnamese-Legal-QA-RAG"


class QueryRequest(BaseModel):
    """Public query request payload."""

    question: str = Field(min_length=1, max_length=2000)
    retrieval_mode: Literal["vector", "vector_cypher", "adaptive"] = "vector"
    top_k: int = Field(default=5, ge=1, le=10)


class QueryResponse(BaseModel):
    """Standardized response contract matching docs/api-contract.md."""

    answer: str
    citations: list[CitationItem] = Field(default_factory=list)
    retrieval: dict[str, Any]
    abstained: bool = False
    request_id: str
