"""Unit tests for KG extraction sanitization and schema invariants."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.core.llm import LLMClient
from ingestion.build_kg import ALLOWED_RELATIONSHIPS, extract_kg_from_chunk


def test_allowed_relationships_phase_1() -> None:
    expected = {
        "MENTIONS",
        "PERMITS",
        "PROHIBITS",
        "REQUIRES",
        "EXCEPTION_TO",
        "RELATED_TO",
    }
    assert ALLOWED_RELATIONSHIPS == expected


def test_extract_kg_from_chunk_sanitization() -> None:
    mock_llm = MagicMock(spec=LLMClient)
    mock_llm.extract_structured.return_value = {
        "entities": [
            {"name": "Bộ Tài nguyên và Môi trường", "type": "LegalEntity"},
            {"name": "Cấp giấy phép môi trường", "type": "LegalAction"},
            {"name": "Không hợp lệ", "type": "ArbitraryType"},  # should fallback to LegalEntity
        ],
        "relationships": [
            {"source": "Bộ Tài nguyên và Môi trường", "target": "Cấp giấy phép môi trường", "type": "PERMITS"},
            {"source": "A", "target": "B", "type": "UNKNOWN_RELATION"},  # should be filtered out
        ],
    }

    result = extract_kg_from_chunk("Đoạn văn bản luật mẫu", mock_llm)

    # Check entities
    assert len(result["entities"]) == 3
    assert result["entities"][0]["name"] == "Bộ Tài nguyên và Môi trường"
    assert result["entities"][0]["normalized_name"] == "bộ tài nguyên và môi trường"
    assert result["entities"][2]["type"] == "LegalEntity"

    # Check relationships (unknown relationship must be omitted)
    assert len(result["relationships"]) == 1
    assert result["relationships"][0]["type"] == "PERMITS"
