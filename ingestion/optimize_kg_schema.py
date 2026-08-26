"""Optimize Knowledge Graph Schema:
1. Entity Resolution & Canonicalization (Merge aliases into canonical entities)
2. Multi-Labeling (Assign :Authority, :LegalAction, :Condition, :Sanction)
3. Graph Pruning & Cleanup
"""

from __future__ import annotations

import logging
from app.config import get_settings
from app.core.neo4j_client import Neo4jClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.optimize_kg_schema")

# Canonical aliases mapping: alias -> canonical target
CANONICAL_MAPPING = [
    {"alias": "bộ tn&mt", "canonical": "Bộ Tài nguyên và Môi trường"},
    {"alias": "bộ tn và mt", "canonical": "Bộ Tài nguyên và Môi trường"},
    {"alias": "bộ tài nguyên & môi trường", "canonical": "Bộ Tài nguyên và Môi trường"},
    {"alias": "ubnd cấp tỉnh", "canonical": "Ủy ban nhân dân cấp tỉnh"},
    {"alias": "ubnd tỉnh", "canonical": "Ủy ban nhân dân cấp tỉnh"},
    {"alias": "ủy ban nhân dân tỉnh", "canonical": "Ủy ban nhân dân cấp tỉnh"},
    {"alias": "ubnd cấp huyện", "canonical": "Ủy ban nhân dân cấp huyện"},
    {"alias": "ubnd huyện", "canonical": "Ủy ban nhân dân cấp huyện"},
    {"alias": "chủ dự án đầu tư", "canonical": "chủ dự án"},
    {"alias": "gpmt", "canonical": "giấy phép môi trường"},
    {"alias": "đtm", "canonical": "đánh giá tác động môi trường"},
    {"alias": "bộ qp", "canonical": "Bộ Quốc phòng"},
    {"alias": "bộ ca", "canonical": "Bộ Công an"},
]


def run_entity_resolution(client: Neo4jClient) -> None:
    """Merge alias entity nodes into canonical target entities."""
    logger.info("Executing Entity Resolution & Canonicalization...")
    merge_cypher = """
    MATCH (alias:LegalEntity)
    WHERE toLower(alias.name) = toLower($alias) OR alias.normalized_name = toLower($alias)
    WITH alias
    MERGE (canonical:LegalEntity {name: $canonical})
    ON CREATE SET canonical.normalized_name = toLower($canonical),
                  canonical.entity_type = coalesce(alias.entity_type, 'LegalEntity')
    WITH alias, canonical
    WHERE id(alias) <> id(canonical)

    // Re-link incoming MENTIONS
    OPTIONAL MATCH (c:Chunk)-[r:MENTIONS]->(alias)
    FOREACH (_ IN CASE WHEN r IS NOT NULL THEN [1] ELSE [] END |
        MERGE (c)-[:MENTIONS]->(canonical)
        DELETE r
    )

    // Re-link outgoing relationships
    OPTIONAL MATCH (alias)-[r_out]->(target)
    WHERE target <> canonical
    FOREACH (_ IN CASE WHEN type(r_out) = 'PERMITS' THEN [1] ELSE [] END | MERGE (canonical)-[:PERMITS]->(target) DELETE r_out)
    FOREACH (_ IN CASE WHEN type(r_out) = 'REQUIRES' THEN [1] ELSE [] END | MERGE (canonical)-[:REQUIRES]->(target) DELETE r_out)
    FOREACH (_ IN CASE WHEN type(r_out) = 'PROHIBITS' THEN [1] ELSE [] END | MERGE (canonical)-[:PROHIBITS]->(target) DELETE r_out)
    FOREACH (_ IN CASE WHEN type(r_out) = 'EXCEPTION_TO' THEN [1] ELSE [] END | MERGE (canonical)-[:EXCEPTION_TO]->(target) DELETE r_out)
    FOREACH (_ IN CASE WHEN type(r_out) = 'RELATED_TO' THEN [1] ELSE [] END | MERGE (canonical)-[:RELATED_TO]->(target) DELETE r_out)

    // Re-link incoming relationships
    OPTIONAL MATCH (source)-[r_in]->(alias)
    WHERE source <> canonical
    FOREACH (_ IN CASE WHEN type(r_in) = 'PERMITS' THEN [1] ELSE [] END | MERGE (source)-[:PERMITS]->(canonical) DELETE r_in)
    FOREACH (_ IN CASE WHEN type(r_in) = 'REQUIRES' THEN [1] ELSE [] END | MERGE (source)-[:REQUIRES]->(canonical) DELETE r_in)
    FOREACH (_ IN CASE WHEN type(r_in) = 'PROHIBITS' THEN [1] ELSE [] END | MERGE (source)-[:PROHIBITS]->(canonical) DELETE r_in)
    FOREACH (_ IN CASE WHEN type(r_in) = 'EXCEPTION_TO' THEN [1] ELSE [] END | MERGE (source)-[:EXCEPTION_TO]->(canonical) DELETE r_in)
    FOREACH (_ IN CASE WHEN type(r_in) = 'RELATED_TO' THEN [1] ELSE [] END | MERGE (source)-[:RELATED_TO]->(canonical) DELETE r_in)

    DETACH DELETE alias
    """

    for item in CANONICAL_MAPPING:
        res = client.execute_query(merge_cypher, parameters=item)
        logger.info("Merged alias '%s' -> canonical '%s'", item["alias"], item["canonical"])

    logger.info("Entity resolution complete.")


def run_multi_labeling_and_cleanup(client: Neo4jClient) -> None:
    """Assign multi-labels to LegalEntities based on semantic classifications."""
    logger.info("Applying Multi-Labeling to Knowledge Graph nodes...")

    # 1. Authority label
    client.execute_query(
        """
        MATCH (e:LegalEntity)
        WHERE e.normalized_name CONTAINS 'bộ '
           OR e.normalized_name CONTAINS 'ubnd'
           OR e.normalized_name CONTAINS 'ủy ban'
           OR e.normalized_name CONTAINS 'cơ quan'
           OR e.normalized_name CONTAINS 'thủ tướng'
           OR e.normalized_name CONTAINS 'chính phủ'
        SET e:Authority
        """
    )

    # 2. LegalAction & Condition labels
    client.execute_query("MATCH (e:LegalEntity {entity_type: 'LegalAction'}) SET e:LegalAction")
    client.execute_query("MATCH (e:LegalEntity {entity_type: 'Condition'}) SET e:Condition")

    # 3. Sanction & Penalty label
    client.execute_query(
        """
        MATCH (e:LegalEntity)
        WHERE e.normalized_name CONTAINS 'phạt'
           OR e.normalized_name CONTAINS 'tước'
           OR e.normalized_name CONTAINS 'đình chỉ'
           OR e.normalized_name CONTAINS 'thu hồi'
           OR e.normalized_name CONTAINS 'tịch thu'
        SET e:Sanction
        """
    )

    # 4. Clean dangling legacy nodes
    client.execute_query(
        """
        MATCH (n)
        WHERE NOT (n:Chunk OR n:ChildChunk OR n:ParentChunk OR n:Chapter OR n:Law OR n:LegalEntity)
        DETACH DELETE n
        """
    )

    logger.info("Multi-labeling and cleanup complete.")


def print_optimization_stats(client: Neo4jClient) -> None:
    stats = client.execute_query(
        """
        CALL { MATCH (a:Authority) RETURN count(a) AS authorities }
        CALL { MATCH (s:Sanction) RETURN count(s) AS sanctions }
        CALL { MATCH (e:LegalEntity) RETURN count(e) AS entities }
        CALL { MATCH ()-[r:MENTIONS]->() RETURN count(r) AS mentions }
        CALL { MATCH ()-[r:PERMITS|PROHIBITS|REQUIRES|EXCEPTION_TO]->() RETURN count(r) AS logic_rels }
        RETURN authorities, sanctions, entities, mentions, logic_rels
        """
    )
    logger.info("Optimized Knowledge Graph Stats: %s", stats[0] if stats else {})


if __name__ == "__main__":
    client = Neo4jClient(get_settings())
    run_entity_resolution(client)
    run_multi_labeling_and_cleanup(client)
    print_optimization_stats(client)
