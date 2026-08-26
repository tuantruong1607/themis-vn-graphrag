"""Builds hierarchical Parent-Child Knowledge Graph topology in Neo4j AuraDB."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.core.neo4j_client import Neo4jClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ingestion.build_hierarchical_kg")


def setup_hierarchical_schema(client: Neo4jClient) -> None:
    """Create constraints and vector indexes for the hierarchical legal graph."""
    logger.info("Setting up constraints and vector indexes...")

    # Constraints
    client.execute_query(
        "CREATE CONSTRAINT law_id_unique IF NOT EXISTS FOR (l:Law) REQUIRE l.law_id IS UNIQUE"
    )
    client.execute_query(
        "CREATE CONSTRAINT chapter_id_unique IF NOT EXISTS FOR (ch:Chapter) REQUIRE ch.chapter_id IS UNIQUE"
    )
    client.execute_query(
        "CREATE CONSTRAINT parent_article_id_unique IF NOT EXISTS FOR (p:ParentChunk) REQUIRE p.article_id IS UNIQUE"
    )
    client.execute_query(
        "CREATE CONSTRAINT child_evidence_id_unique IF NOT EXISTS FOR (c:ChildChunk) REQUIRE c.evidence_id IS UNIQUE"
    )

    logger.info("Constraints verified.")


def ingest_hierarchical_graph(
    client: Neo4jClient,
    hierarchical_chunks_file: Path = Path("data/processed/hierarchical_chunks.json"),
    reset_existing_hierarchy: bool = True,
) -> None:
    """Ingest only verified hierarchy and keep unclassified chunks unlinked."""
    with open(hierarchical_chunks_file, encoding="utf-8") as f:
        chunks = json.load(f)

    logger.info("Ingesting %d hierarchical chunks into Neo4j AuraDB...", len(chunks))

    if reset_existing_hierarchy:
        client.execute_query("MATCH ()-[r:CHILD_OF|NEXT_CLAUSE]->() DELETE r")
        client.execute_query("MATCH (p:ParentChunk) DETACH DELETE p")
        client.execute_query("MATCH (ch:Chapter) DETACH DELETE ch")
        client.execute_query("MATCH (l:Law) DETACH DELETE l")
        client.execute_query(
            "MATCH (c:Chunk) REMOVE c:ChildChunk, c.article_id, c.article_number, "
            "c.article_title, c.clause_number, c.chapter_number, c.chapter_title"
        )

    # 1. Ingest Law & Chapter hierarchy
    for item in chunks:
        # Every chunk receives corpus provenance, even when its article cannot
        # be established from the excerpt itself.
        client.execute_query(
            """
            MERGE (l:Law {law_id: $law_id})
            SET l.name = $law_name,
                l.document_number = $document_number,
                l.official_source_url = $official_source_url
            MATCH (c:Chunk {evidence_id: $evidence_id})
            SET c.raw_content = $raw_content,
                c.enriched_content = $enriched_content,
                c.source_row_ids = $source_row_ids,
                c.law_id = $law_id,
                c.law_name = $law_name,
                c.document_number = $document_number,
                c.official_source_url = $official_source_url,
                c.metadata_status = $metadata_status
            """,
            {
                "law_id": item["law_id"],
                "law_name": item["law_name"],
                "document_number": item.get("document_number"),
                "official_source_url": item.get("official_source_url"),
                "evidence_id": item["evidence_id"],
                "raw_content": item["raw_content"],
                "enriched_content": item["enriched_content"],
                "source_row_ids": item["source_row_ids"],
                "metadata_status": item["metadata_status"],
            },
        )

        if item.get("article_id") is None:
            continue

        # Only verified article headings create ParentChunk relationships.
        client.execute_query(
            """
            MATCH (l:Law {law_id: $law_id})
            MERGE (p:ParentChunk {article_id: $article_id})
            SET p.article_number = $article_number, p.title = $article_title

            FOREACH (_ IN CASE WHEN $chapter_id IS NULL THEN [1] ELSE [] END |
                MERGE (l)-[:HAS_ARTICLE]->(p)
            )
            FOREACH (_ IN CASE WHEN $chapter_id IS NOT NULL THEN [1] ELSE [] END |
                MERGE (ch:Chapter {chapter_id: $chapter_id})
                SET ch.number = $chapter_number, ch.title = $chapter_title
                MERGE (l)-[:HAS_CHAPTER]->(ch)
                MERGE (ch)-[:CONTAINS_ARTICLE]->(p)
            )

            MATCH (c:Chunk {evidence_id: $evidence_id})
            SET c:ChildChunk,
                c.clause_number = $clause_number,
                c.article_id = $article_id,
                c.article_number = $article_number,
                c.article_title = $article_title,
                c.chapter_number = $chapter_number,
                c.chapter_title = $chapter_title

            MERGE (p)-[:HAS_CLAUSE]->(c)
            MERGE (c)-[:CHILD_OF]->(p)
            """,
            {
                "law_id": item["law_id"],
                "chapter_id": item["chapter_id"],
                "chapter_number": item["chapter_number"],
                "chapter_title": item["chapter_title"],
                "article_id": item["article_id"],
                "article_number": item["article_number"],
                "article_title": item["article_title"],
                "evidence_id": item["evidence_id"],
                "clause_number": item["clause_number"],
            },
        )

    # 2. Build NEXT_CLAUSE sequences within each Parent Article
    client.execute_query(
        """
        MATCH (p:ParentChunk)-[:HAS_CLAUSE]->(c:ChildChunk)
        WITH p, c ORDER BY c.clause_number ASC
        WITH p, collect(c) AS clauses
        UNWIND range(0, size(clauses)-2) AS i
        WITH clauses[i] AS current_clause, clauses[i+1] AS next_clause
        MERGE (current_clause)-[:NEXT_CLAUSE]->(next_clause)
        """
    )

    logger.info("Hierarchical Parent-Child Knowledge Graph construction complete!")


def print_hierarchy_stats(client: Neo4jClient) -> None:
    """Print hierarchy verification statistics."""
    stats = client.execute_query(
        """
        CALL { MATCH (l:Law) RETURN count(l) AS laws }
        CALL { MATCH (ch:Chapter) RETURN count(ch) AS chapters }
        CALL { MATCH (p:ParentChunk) RETURN count(p) AS parent_articles }
        CALL { MATCH (c:ChildChunk) RETURN count(c) AS child_clauses }
        CALL { MATCH ()-[r:CHILD_OF]->() RETURN count(r) AS child_of_rels }
        CALL { MATCH ()-[r:NEXT_CLAUSE]->() RETURN count(r) AS next_clause_rels }
        RETURN laws, chapters, parent_articles, child_clauses, child_of_rels, next_clause_rels
        """
    )
    logger.info("Neo4j Hierarchy Topology Stats: %s", json.dumps(stats[0] if stats else {}, indent=2))


if __name__ == "__main__":
    client = Neo4jClient(get_settings())
    setup_hierarchical_schema(client)
    ingest_hierarchical_graph(client)
    print_hierarchy_stats(client)
