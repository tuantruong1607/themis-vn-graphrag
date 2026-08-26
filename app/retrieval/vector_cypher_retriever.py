"""Hierarchical Small-to-Big Retriever with Graph-Guided Hybrid Re-ranking 2.0."""

from __future__ import annotations

import logging
import time

from app.config import Settings, get_settings
from app.core.embeddings import EmbeddingsClient
from app.core.neo4j_client import Neo4jClient
from app.retrieval.base import BaseRetriever
from app.retrieval.graph_reranker import GraphReranker
from app.retrieval.mapping import rows_to_evidence_items
from app.schemas import RetrievalMetadata, RetrievalResult

logger = logging.getLogger("app.retrieval.vector_cypher")

# Stop-Entities list: generic words that create noisy supernode hub connections
STOP_ENTITIES = [
    "công ty",
    "cá nhân",
    "tổ chức",
    "doanh nghiệp",
    "người",
    "bên",
    "quy định",
    "pháp luật",
    "nhà nước",
    "cơ sở",
    "dự án",
    "hoạt động",
    "điều",
    "khoản",
]

HIERARCHICAL_PRUNED_VECTOR_CYPHER = """
CALL db.index.vector.queryNodes('chunk_embedding_vector', $candidate_limit, $query_embedding)
YIELD node, score
WITH node AS chunk, score
WHERE size(coalesce(chunk.source_row_ids, [])) > 0
  AND all(row_id IN chunk.source_row_ids WHERE row_id < $corpus_record_end)
OPTIONAL MATCH (chunk)-[:CHILD_OF]->(parent:ParentChunk)
OPTIONAL MATCH (chunk)-[:MENTIONS]->(e:LegalEntity)
WHERE NOT toLower(e.name) IN $stop_entities AND NOT coalesce(e.normalized_name, '') IN $stop_entities
OPTIONAL MATCH (e)-[r:PERMITS|PROHIBITS|REQUIRES|EXCEPTION_TO|RELATED_TO]->(target:LegalEntity)
WHERE NOT toLower(target.name) IN $stop_entities AND NOT coalesce(target.normalized_name, '') IN $stop_entities
WITH chunk, parent, score,
     collect(DISTINCT e.name) AS raw_entities,
     collect(DISTINCT CASE WHEN r IS NOT NULL AND target IS NOT NULL THEN type(r) + ': ' + coalesce(e.name, '') + ' -> ' + coalesce(target.name, '') ELSE null END) AS raw_relations
RETURN chunk.evidence_id AS evidence_id,
       coalesce(chunk.raw_content, chunk.content) AS content,
       chunk.raw_content AS raw_content,
       parent.article_number AS parent_article_number,
       parent.title AS parent_article_title,
       chunk.source_row_ids AS source_row_ids,
       score,
       [x IN raw_entities WHERE x IS NOT NULL] AS entities,
       [x IN raw_relations WHERE x IS NOT NULL] AS relationships
ORDER BY score DESC
"""


class VectorCypherRetriever(BaseRetriever):
    """Retrieves ChildChunk candidates (M=25) and re-ranks them using GraphReranker 2.0."""

    def __init__(
        self,
        settings: Settings | None = None,
        neo4j_client: Neo4jClient | None = None,
        embeddings_client: EmbeddingsClient | None = None,
        reranker: GraphReranker | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.neo4j = neo4j_client or Neo4jClient(settings=self.settings)
        self.embeddings = embeddings_client or EmbeddingsClient(settings=self.settings)
        self.reranker = reranker or GraphReranker()

    def retrieve(self, query: str, top_k: int = 5, query_type: str = "factoid") -> RetrievalResult:
        start_time = time.perf_counter()
        k = top_k or self.settings.default_top_k
        # Candidate Pool: expanded to M=25 for multi-hop recall breadth
        candidate_limit = max(25, k * 5)

        # 1. Embed query
        query_embedding = self.embeddings.embed_query(query)

        # 2. Run Stop-Entity Pruned Vector candidate retrieval on Neo4j
        results = self.neo4j.execute_query(
            HIERARCHICAL_PRUNED_VECTOR_CYPHER,
            parameters={
                "candidate_limit": candidate_limit,
                "query_embedding": query_embedding,
                "stop_entities": STOP_ENTITIES,
                "corpus_record_end": self.settings.corpus_record_end_exclusive,
            },
        )

        candidate_items = rows_to_evidence_items(results, include_graph_metadata=True)

        # 4. Graph-Guided Hybrid Re-ranking 2.0 with Synergy & Diversity MMR
        reranked_items = self.reranker.rerank(
            query=query,
            candidates=candidate_items,
            top_k=k,
            query_type=query_type,
        )

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.info(
            "VectorCypherRetriever: fetched %d candidates (M=25), re-ranked to Top-%d in %.2fms",
            len(candidate_items),
            len(reranked_items),
            elapsed_ms,
        )

        return RetrievalResult(
            items=reranked_items,
            metadata=RetrievalMetadata(
                method="vector_cypher",
                top_k=k,
                latency_ms=int(elapsed_ms),
                graph_hops=1,
            ),
        )
