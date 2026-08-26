"""Unit tests for Vector and VectorCypher retrievers and evaluation metrics."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.core.embeddings import EmbeddingsClient
from app.core.neo4j_client import Neo4jClient
from app.retrieval.vector_cypher_retriever import VectorCypherRetriever
from app.retrieval.vector_retriever import VectorRetriever
from evaluation.run_retrieval_eval import evaluate_single_retrieval


def test_evaluate_single_retrieval_metrics() -> None:
    gold_ids = ["sha256:chunk_A", "sha256:chunk_B"]

    # Case 1: Perfect retrieval rank 1 and 2
    retrieved_1 = ["sha256:chunk_A", "sha256:chunk_B", "sha256:chunk_C"]
    m1 = evaluate_single_retrieval(retrieved_1, gold_ids)
    assert m1["hit_at_1"] == 1.0
    assert m1["hit_at_3"] == 1.0
    assert m1["hit_at_5"] == 1.0
    assert m1["all_required_at_5"] == 1.0
    assert m1["mrr"] == 1.0

    # Case 2: Only 1 gold item at rank 2
    retrieved_2 = ["sha256:chunk_X", "sha256:chunk_B", "sha256:chunk_Y"]
    m2 = evaluate_single_retrieval(retrieved_2, gold_ids)
    assert m2["hit_at_1"] == 0.0
    assert m2["hit_at_3"] == 1.0
    assert m2["all_required_at_5"] == 0.0  # missing chunk_A
    assert m2["mrr"] == 0.5

    # Case 3: Complete miss
    retrieved_3 = ["sha256:chunk_X", "sha256:chunk_Y", "sha256:chunk_Z"]
    m3 = evaluate_single_retrieval(retrieved_3, gold_ids)
    assert m3["hit_at_5"] == 0.0
    assert m3["all_required_at_5"] == 0.0
    assert m3["mrr"] == 0.0


def test_vector_retriever_mocked() -> None:
    mock_neo4j = MagicMock(spec=Neo4jClient)
    mock_embeddings = MagicMock(spec=EmbeddingsClient)

    mock_embeddings.embed_query.return_value = [0.1] * 1536
    mock_neo4j.execute_query.return_value = [
        {
            "evidence_id": "sha256:abc",
            "content": "Nội dung điều 5",
            "source_row_ids": [1, 2],
            "score": 0.95,
        }
    ]

    retriever = VectorRetriever(
        neo4j_client=mock_neo4j,
        embeddings_client=mock_embeddings,
    )
    result = retriever.retrieve("Điều 5 quy định gì?", top_k=1)

    assert len(result.items) == 1
    assert result.items[0].evidence_id == "sha256:abc"
    assert result.items[0].score == 0.95
    assert result.metadata.method == "vector"
    assert result.metadata.graph_hops == 0
    params = mock_neo4j.execute_query.call_args.kwargs["parameters"]
    assert params["corpus_record_end"] == 206
    assert params["candidate_limit"] >= 25


def test_vector_cypher_retriever_mocked() -> None:
    mock_neo4j = MagicMock(spec=Neo4jClient)
    mock_embeddings = MagicMock(spec=EmbeddingsClient)

    mock_embeddings.embed_query.return_value = [0.1] * 1536
    mock_neo4j.execute_query.return_value = [
        {
            "evidence_id": "sha256:abc",
            "content": "Nội dung điều 5",
            "source_row_ids": [1],
            "score": 0.92,
            "entities": ["Bộ TN&MT", "Cá nhân"],
            "relationships": ["PERMITS: Bộ TN&MT -> Cấp phép"],
        }
    ]

    retriever = VectorCypherRetriever(
        neo4j_client=mock_neo4j,
        embeddings_client=mock_embeddings,
    )
    result = retriever.retrieve("Ai có thẩm quyền cấp phép?", top_k=1)

    assert len(result.items) == 1
    assert result.items[0].evidence_id == "sha256:abc"
    assert len(result.items[0].entities) == 2
    assert len(result.items[0].relationships) == 1
    assert result.metadata.method == "vector_cypher"
    assert result.metadata.graph_hops == 1
    params = mock_neo4j.execute_query.call_args.kwargs["parameters"]
    assert params["corpus_record_end"] == 206
