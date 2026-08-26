"""Regression tests for the shared Neo4j-to-evidence mapping helper."""

from app.retrieval.mapping import rows_to_evidence_items


def test_rows_to_evidence_items_maps_core_fields_and_defaults() -> None:
    items = rows_to_evidence_items(
        [
            {
                "evidence_id": "sha256:abc",
                "content": "Điều 5",
                "score": 0.91,
                "source_row_ids": [1, 2],
                "entities": ["Bộ Tài nguyên"],
                "relationships": ["PERMITS: A -> B"],
            }
        ]
    )

    assert items[0].evidence_id == "sha256:abc"
    assert items[0].score == 0.91
    assert items[0].source_row_ids == [1, 2]
    assert items[0].entities == []
    assert items[0].relationships == []


def test_rows_to_evidence_items_can_include_graph_metadata() -> None:
    items = rows_to_evidence_items(
        [{"evidence_id": "sha256:abc", "entities": ["A"], "relationships": ["RELATED_TO"]}],
        include_graph_metadata=True,
    )

    assert items[0].entities == ["A"]
    assert items[0].relationships == ["RELATED_TO"]
