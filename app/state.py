"""Typed GraphState definition for LangGraph state transitions."""

from __future__ import annotations

from typing import Any, Literal, TypedDict
from app.schemas import CitationItem, EvidenceItem


class GraphState(TypedDict, total=False):
    """The central state dictionary passed between nodes in the LangGraph workflow."""

    session_id: str
    question: str
    chat_history: str
    normalized_question: str
    query_type: Literal["factoid", "multi_hop", "structured_counting", "unknown"]
    retrieval_mode: str
    top_k: int
    case_fact_sheet: dict[str, Any]
    retrieved_items: list[EvidenceItem]
    graded_items: list[EvidenceItem]
    citations: list[CitationItem]
    answer: str
    grounded: bool
    should_abstain: bool
    retry_count: int
    trace: dict[str, Any]

    # 3-Layer Trap Parameter Guard fields
    requires_exact_number: bool
    target_param_type: str | None
    missing_target_parameter: bool

    # Input Layer PII Guardrail fields (Vietnam PDPL 2025)
    has_pii: bool
    detected_pii: list[dict[str, Any]]
