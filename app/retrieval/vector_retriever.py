"""Vector-only retriever using Neo4j Vector Index."""

from __future__ import annotations

import logging
import time

from app.config import Settings, get_settings
from app.core.embeddings import EmbeddingsClient
from app.core.neo4j_client import Neo4jClient
from app.retrieval.base import BaseRetriever
from app.retrieval.mapping import rows_to_evidence_items
from app.schemas import RetrievalMetadata, RetrievalResult

logger = logging.getLogger("app.retrieval.vector")

VECTOR_SEARCH_CYPHER = """
CALL db.index.vector.queryNodes('chunk_embedding_vector', $candidate_limit, $query_embedding)
YIELD node, score
WITH node, score
WHERE size(coalesce(node.source_row_ids, [])) > 0
  AND all(row_id IN node.source_row_ids WHERE row_id < $corpus_record_end)
RETURN node.evidence_id AS evidence_id,
       node.content AS content,
       node.source_row_ids AS source_row_ids,
       score
ORDER BY score DESC
LIMIT $top_k
"""


class VectorRetriever(BaseRetriever):
    """Retrieves legal evidence chunks using dense vector cosine similarity."""

    def __init__(
        self,
        settings: Settings | None = None,
        neo4j_client: Neo4jClient | None = None,
        embeddings_client: EmbeddingsClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.neo4j = neo4j_client or Neo4jClient(settings=self.settings)
        self.embeddings = embeddings_client or EmbeddingsClient(settings=self.settings)

    def retrieve(self, query: str, top_k: int = 5) -> RetrievalResult:
        start_time = time.perf_counter()
        k = top_k or self.settings.default_top_k

        # 1. Embed query
        query_embedding = self.embeddings.embed_query(query)

        # 2. Run vector search on Neo4j
        results = self.neo4j.execute_query(
            VECTOR_SEARCH_CYPHER,
            parameters={
                "top_k": k,
                "candidate_limit": max(25, k * 5),
                "query_embedding": query_embedding,
                "corpus_record_end": self.settings.corpus_record_end_exclusive,
            },
        )

        items = rows_to_evidence_items(results)

        latency_ms = int((time.perf_counter() - start_time) * 1000)
        logger.debug("VectorRetriever: query='%s', top_k=%d, found=%d, latency=%dms", query[:40], k, len(items), latency_ms)

        return RetrievalResult(
            items=items,
            metadata=RetrievalMetadata(
                method="vector",
                top_k=k,
                latency_ms=latency_ms,
                graph_hops=0,
            ),
        )
