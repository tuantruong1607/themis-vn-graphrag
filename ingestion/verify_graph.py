"""Verify Neo4j graph integrity, counts, and vector index status."""

from __future__ import annotations

import argparse
import logging
from typing import Any

from app.config import get_settings
from app.core.neo4j_client import Neo4jClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.verify_graph")


def verify_graph_state(client: Neo4jClient | None = None) -> dict[str, Any]:
    """Inspect and return current statistics from Neo4j."""
    neo4j_client = client or Neo4jClient(settings=get_settings())

    if not neo4j_client.verify_connectivity():
        raise ConnectionError("Cannot connect to Neo4j database.")

    logger.info("Gathering Graph DB statistics...")

    # Node counts
    node_query = """
    MATCH (n)
    RETURN labels(n)[0] AS label, count(n) AS count
    ORDER BY count DESC
    """
    node_counts = neo4j_client.execute_query(node_query)

    # Relationship counts
    rel_query = """
    MATCH ()-[r]->()
    RETURN type(r) AS rel_type, count(r) AS count
    ORDER BY count DESC
    """
    rel_counts = neo4j_client.execute_query(rel_query)

    # Vector index status
    index_query = """
    SHOW INDEXES
    YIELD name, type, state, populationPercent
    WHERE type = 'VECTOR'
    RETURN name, type, state, populationPercent
    """
    index_status = neo4j_client.execute_query(index_query)

    # Sample expanded graph path
    sample_query = """
    MATCH (c:Chunk)-[:MENTIONS]->(e:LegalEntity)
    RETURN c.evidence_id AS evidence_id, e.name AS entity_name
    LIMIT 5
    """
    sample_paths = neo4j_client.execute_query(sample_query)

    report = {
        "node_counts": {r["label"]: r["count"] for r in node_counts if r.get("label")},
        "relationship_counts": {r["rel_type"]: r["count"] for r in rel_counts if r.get("rel_type")},
        "vector_indexes": index_status,
        "sample_mentions": sample_paths,
    }

    logger.info("=== Graph Statistics ===")
    logger.info("Nodes: %s", report["node_counts"])
    logger.info("Relationships: %s", report["relationship_counts"])
    logger.info("Vector Indexes: %s", report["vector_indexes"])
    logger.info("Sample (:Chunk)-[:MENTIONS]->(:LegalEntity): %d items found.", len(sample_paths))

    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Neo4j GraphRAG graph state.")
    parser.parse_args()
    verify_graph_state()


if __name__ == "__main__":
    main()
