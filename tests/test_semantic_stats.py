"""Regression tests for the public semantic-cache statistics API."""

from pathlib import Path

from app.memory.semantic import SemanticMemory


def test_semantic_memory_exposes_cache_stats(tmp_path: Path) -> None:
    class DummyEmbedder:
        def embed_query(self, _text: str) -> list[float]:
            return [1.0, 0.0]

    memory = SemanticMemory(
        db_path=tmp_path / "semantic.db",
        embedding_client=DummyEmbedder(),
    )

    assert memory.get_cache_stats() == {
        "total_cached_pairs": 0,
        "total_cache_hits": 0,
    }
