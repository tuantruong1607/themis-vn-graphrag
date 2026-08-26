"""Diagnostic analysis script for Neo4j Knowledge Graph topology and optimization."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.config import get_settings
from app.core.neo4j_client import Neo4jClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("analyze_kg")


def analyze_kg_topology() -> dict[str, any]:
    client = Neo4jClient(settings=get_settings())
    report: dict[str, any] = {}

    logger.info("1. Top 15 Most Connected Legal Entities (Degree Centrality / Hubs)...")
    top_entities_query = """
    MATCH (e:LegalEntity)
    OPTIONAL MATCH (c:Chunk)-[:MENTIONS]->(e)
    OPTIONAL MATCH (e)-[r]-(other) WHERE NOT other:Chunk
    WITH e.name AS entity_name, e.entity_type AS entity_type, count(DISTINCT c) AS chunk_mentions, count(DISTINCT r) AS rel_degree
    RETURN entity_name, entity_type, chunk_mentions, rel_degree, (chunk_mentions + rel_degree) AS total_degree
    ORDER BY total_degree DESC
    LIMIT 15
    """
    report["top_entities"] = client.execute_query(top_entities_query)

    logger.info("2. Distribution of Entity Types...")
    entity_types_query = """
    MATCH (e:LegalEntity)
    RETURN e.entity_type AS entity_type, count(e) AS count
    ORDER BY count DESC
    """
    report["entity_types"] = client.execute_query(entity_types_query)

    logger.info("3. Relationship Types & Connectivity Patterns...")
    rel_patterns_query = """
    MATCH (s)-[r]->(t)
    WHERE NOT s:Chunk AND NOT t:Chunk
    RETURN labels(s)[0] AS source_label, type(r) AS rel_type, labels(t)[0] AS target_label, count(r) AS count
    ORDER BY count DESC
    """
    report["rel_patterns"] = client.execute_query(rel_patterns_query)

    logger.info("4. Multi-hop / Exception Paths (High-value reasoning chains)...")
    exception_paths_query = """
    MATCH path = (s:LegalEntity)-[:EXCEPTION_TO]->(t:LegalEntity)
    RETURN s.name AS exception_condition, t.name AS base_condition
    LIMIT 5
    """
    report["sample_exceptions"] = client.execute_query(exception_paths_query)

    logger.info("5. Multi-chunk shared entities (Bridges for Multi-hop RAG)...")
    bridges_query = """
    MATCH (c1:Chunk)-[:MENTIONS]->(e:LegalEntity)<-[:MENTIONS]-(c2:Chunk)
    WHERE elementId(c1) < elementId(c2)
    WITH e.name AS bridge_entity, count(DISTINCT c1) + count(DISTINCT c2) AS connected_chunks_count, count(*) AS shared_pairs
    RETURN bridge_entity, shared_pairs
    ORDER BY shared_pairs DESC
    LIMIT 10
    """
    report["bridge_entities"] = client.execute_query(bridges_query)

    logger.info("6. Orphan or Isolated Entities (Degree = 0)...")
    orphans_query = """
    MATCH (e:LegalEntity)
    WHERE NOT (e)--()
    RETURN count(e) AS isolated_entities_count
    """
    report["isolated_entities"] = client.execute_query(orphans_query)

    output_file = Path("data/processed/kg_topology_report.json")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    logger.info("Saved KG topology report to '%s'.", output_file)
    return report


if __name__ == "__main__":
    analyze_kg_topology()
