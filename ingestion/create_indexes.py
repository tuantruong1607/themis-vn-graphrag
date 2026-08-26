"""Create idempotent constraints and vector indexes in Neo4j for VietLegal GraphRAG."""

from __future__ import annotations

import argparse
import logging

from app.config import get_settings
from app.core.neo4j_client import Neo4jClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.create_indexes")

# Cypher statements for constraints and vector indexes
CONSTRAINT_CHUNK_EVIDENCE_ID = """
CREATE CONSTRAINT chunk_evidence_id_unique IF NOT EXISTS
FOR (chunk:Chunk) REQUIRE chunk.evidence_id IS UNIQUE;
"""

CONSTRAINT_ENTITY_NORMALIZED_NAME = """
CREATE CONSTRAINT legal_entity_normalized_name_unique IF NOT EXISTS
FOR (entity:LegalEntity) REQUIRE entity.normalized_name IS UNIQUE;
"""

CREATE_VECTOR_INDEX = """
CREATE VECTOR INDEX chunk_embedding_vector IF NOT EXISTS
FOR (chunk:Chunk) ON (chunk.embedding)
OPTIONS {
  indexConfig: {
    `vector.dimensions`: $embedding_dimensions,
    `vector.similarity_function`: 'cosine'
  }
};
"""


def setup_indexes_and_constraints(client: Neo4jClient | None = None) -> None:
    """Create all required schema constraints and vector indexes idempotently."""
    settings = get_settings()
    neo4j_client = client or Neo4jClient(settings=settings)

    logger.info("Verifying Neo4j connection...")
    if not neo4j_client.verify_connectivity():
        raise ConnectionError("Cannot connect to Neo4j. Check your credentials in .env")

    logger.info("1. Creating unique constraint on (:Chunk).evidence_id...")
    neo4j_client.execute_query(CONSTRAINT_CHUNK_EVIDENCE_ID)

    logger.info("2. Creating unique constraint on (:LegalEntity).normalized_name...")
    neo4j_client.execute_query(CONSTRAINT_ENTITY_NORMALIZED_NAME)

    logger.info(
        "3. Creating vector index 'chunk_embedding_vector' (dimensions=%d, similarity='cosine')...",
        settings.embedding_dimensions,
    )
    neo4j_client.execute_query(
        CREATE_VECTOR_INDEX,
        parameters={"embedding_dimensions": settings.embedding_dimensions},
    )

    logger.info("Schema constraints and vector indexes created successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create Neo4j constraints and vector indexes.")
    parser.parse_args()
    setup_indexes_and_constraints()


if __name__ == "__main__":
    main()
