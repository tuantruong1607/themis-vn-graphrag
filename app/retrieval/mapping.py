"""Conversion helpers shared by Neo4j-backed retrievers."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.schemas import EvidenceItem


def rows_to_evidence_items(
    rows: Iterable[Mapping[str, Any]],
    *,
    include_graph_metadata: bool = False,
) -> list[EvidenceItem]:
    """Map Neo4j result rows to the application evidence contract."""
    return [
        EvidenceItem(
            evidence_id=str(row.get("evidence_id", "")),
            content=str(row.get("content", "")),
            score=float(row.get("score", 0.0)),
            source_row_ids=list(row.get("source_row_ids", []) or []),
            entities=list(row.get("entities", []) or []) if include_graph_metadata else [],
            relationships=list(row.get("relationships", []) or [])
            if include_graph_metadata
            else [],
        )
        for row in rows
    ]
