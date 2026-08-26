"""Re-embed all 473 legal chunks using contextual enriched prefixes and update Neo4j AuraDB."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.core.embeddings import EmbeddingsClient
from app.core.neo4j_client import Neo4jClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.reembed")

HIERARCHICAL_CHUNKS_FILE = Path("data/processed/hierarchical_chunks.json")
OUTPUT_CHUNKS_FILE = Path("data/processed/hierarchical_chunks_with_embeddings.json")
BATCH_SIZE = 64


def reembed_and_update_neo4j() -> None:
    settings = get_settings()
    embeddings_client = EmbeddingsClient(settings=settings)
    neo4j_client = Neo4jClient(settings=settings)

    if not HIERARCHICAL_CHUNKS_FILE.exists():
        raise FileNotFoundError(f"Missing {HIERARCHICAL_CHUNKS_FILE}")

    with open(HIERARCHICAL_CHUNKS_FILE, encoding="utf-8") as f:
        chunks: list[dict[str, Any]] = json.load(f)

    logger.info("Loaded %d chunks for contextual re-embedding...", len(chunks))

    # 1. Generate Embeddings for Enriched Content in Batches
    texts_to_embed = [c["enriched_content"] for c in chunks]
    t0 = time.perf_counter()

    all_embeddings = embeddings_client.embed_documents(texts_to_embed, batch_size=BATCH_SIZE)

    embed_duration = time.perf_counter() - t0
    logger.info("Successfully generated %d embeddings in %.2fs.", len(all_embeddings), embed_duration)

    # 2. Attach embeddings to chunk records and save locally
    for idx, vec in enumerate(all_embeddings):
        chunks[idx]["embedding"] = vec

    OUTPUT_CHUNKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_CHUNKS_FILE, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False)
    logger.info("Saved local backup with embeddings to '%s'.", OUTPUT_CHUNKS_FILE)

    # 3. Update Neo4j AuraDB with UNWIND batches
    logger.info("Updating %d chunk embeddings in Neo4j AuraDB...", len(chunks))
    update_cypher = """
    UNWIND $batch AS item
    MATCH (c:Chunk {evidence_id: item.evidence_id})
    SET c.embedding = item.embedding,
        c.enriched_content = item.enriched_content
    """

    db_batch_size = 50
    for i in range(0, len(chunks), db_batch_size):
        batch_items = [
            {
                "evidence_id": c["evidence_id"],
                "embedding": c["embedding"],
                "enriched_content": c["enriched_content"],
            }
            for c in chunks[i : i + db_batch_size]
        ]
        neo4j_client.execute_query(update_cypher, parameters={"batch": batch_items})
        logger.info("Updated Neo4j batch %d/%d...", (i // db_batch_size) + 1, (len(chunks) + db_batch_size - 1) // db_batch_size)

    # 4. Verify Neo4j Embeddings
    check_res = neo4j_client.execute_query(
        """
        MATCH (c:Chunk)
        WHERE c.embedding IS NOT NULL AND size(c.embedding) = 1536
        RETURN count(c) AS valid_embeddings_count
        """
    )
    count = check_res[0]["valid_embeddings_count"] if check_res else 0
    logger.info("Verification Complete: %d / %d chunks in Neo4j have valid 1536-dim enriched embeddings!", count, len(chunks))


if __name__ == "__main__":
    reembed_and_update_neo4j()
