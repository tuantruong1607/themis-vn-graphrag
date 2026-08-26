"""Synchronize the live Neo4j graph with the curated single-law corpus.

The operation preserves embeddings for retained chunks, removes chunks outside
the manifest-selected corpus, rebuilds the entity graph from the extraction
cache, and rebuilds only verified legal hierarchy. It is dry-run by default.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.core.neo4j_client import Neo4jClient
from ingestion.build_hierarchical_kg import (
    ingest_hierarchical_graph,
    setup_hierarchical_schema,
)

logger = logging.getLogger("ingestion.sync_corpus")

RELATIONSHIP_TYPES = (
    "PERMITS",
    "PROHIBITS",
    "REQUIRES",
    "EXCEPTION_TO",
    "RELATED_TO",
)


def _load_json(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def inspect_sync(client: Neo4jClient, valid_ids: list[str]) -> dict[str, int]:
    """Return the exact live impact without mutating Neo4j."""
    rows = client.execute_query(
        """
        CALL { MATCH (c:Chunk) RETURN count(c) AS current_chunks }
        CALL {
          MATCH (c:Chunk) WHERE NOT c.evidence_id IN $valid_ids
          RETURN count(c) AS chunks_to_remove
        }
        CALL {
          UNWIND $valid_ids AS evidence_id
          OPTIONAL MATCH (c:Chunk {evidence_id: evidence_id})
          WITH evidence_id, c WHERE c IS NULL
          RETURN count(evidence_id) AS missing_valid_chunks
        }
        RETURN current_chunks, chunks_to_remove, missing_valid_chunks
        """,
        {"valid_ids": valid_ids},
    )
    return rows[0] if rows else {
        "current_chunks": 0,
        "chunks_to_remove": 0,
        "missing_valid_chunks": len(valid_ids),
    }


def _rebuild_entity_graph(
    client: Neo4jClient,
    chunks: list[dict[str, Any]],
    kg_cache: dict[str, dict[str, Any]],
    batch_size: int = 50,
) -> None:
    client.execute_query(
        "MATCH ()-[r:MENTIONS|PERMITS|PROHIBITS|REQUIRES|EXCEPTION_TO|RELATED_TO]->() DELETE r"
    )
    client.execute_query("MATCH (e:LegalEntity) DETACH DELETE e")

    kg_items = [
        {
            "evidence_id": chunk["evidence_id"],
            "entities": kg_cache[chunk["evidence_id"]].get("entities", []),
        }
        for chunk in chunks
    ]
    entity_query = """
    UNWIND $items AS item
    MATCH (c:Chunk {evidence_id: item.evidence_id})
    FOREACH (ent IN item.entities |
      MERGE (e:LegalEntity {normalized_name: ent.normalized_name})
      SET e.name = ent.name, e.entity_type = ent.type
      MERGE (c)-[:MENTIONS]->(e)
    )
    """
    for offset in range(0, len(kg_items), batch_size):
        client.execute_query(entity_query, {"items": kg_items[offset : offset + batch_size]})

    relation_queries = {
        rel_type: (
            "UNWIND $rels AS rel "
            "MATCH (s:LegalEntity {normalized_name: rel.source_norm}) "
            "MATCH (t:LegalEntity {normalized_name: rel.target_norm}) "
            f"MERGE (s)-[:{rel_type}]->(t)"
        )
        for rel_type in RELATIONSHIP_TYPES
    }
    relations_by_type: dict[str, list[dict[str, str]]] = {
        rel_type: [] for rel_type in RELATIONSHIP_TYPES
    }
    for chunk in chunks:
        for relation in kg_cache[chunk["evidence_id"]].get("relationships", []):
            rel_type = relation.get("type")
            if rel_type in relations_by_type:
                relations_by_type[rel_type].append(
                    {
                        "source_norm": str(relation["source"]).lower(),
                        "target_norm": str(relation["target"]).lower(),
                    }
                )
    for rel_type, relations in relations_by_type.items():
        if relations:
            client.execute_query(relation_queries[rel_type], {"rels": relations})


def apply_sync(
    client: Neo4jClient,
    chunks: list[dict[str, Any]],
    kg_cache: dict[str, dict[str, Any]],
    hierarchical_file: Path,
) -> dict[str, int]:
    """Apply a validated corpus sync and return post-sync graph counts."""
    valid_ids = [chunk["evidence_id"] for chunk in chunks]
    impact = inspect_sync(client, valid_ids)
    if impact["missing_valid_chunks"]:
        raise RuntimeError(
            f"Live graph is missing {impact['missing_valid_chunks']} curated chunks; "
            "run the full embedding ingestion before pruning."
        )

    missing_cache = [evidence_id for evidence_id in valid_ids if evidence_id not in kg_cache]
    if missing_cache:
        raise RuntimeError(f"KG extraction cache is missing {len(missing_cache)} curated chunks.")

    client.execute_query(
        "MATCH (c:Chunk) WHERE NOT c.evidence_id IN $valid_ids DETACH DELETE c",
        {"valid_ids": valid_ids},
    )

    update_query = """
    UNWIND $chunks AS row
    MATCH (c:Chunk {evidence_id: row.evidence_id})
    SET c.content = row.content,
        c.source_row_ids = row.source_row_ids,
        c.law_id = row.law_id,
        c.law_name = row.law_name,
        c.document_number = row.document_number,
        c.official_source_url = row.official_source_url
    """
    for offset in range(0, len(chunks), 50):
        client.execute_query(update_query, {"chunks": chunks[offset : offset + 50]})

    _rebuild_entity_graph(client, chunks, kg_cache)
    setup_hierarchical_schema(client)
    ingest_hierarchical_graph(client, hierarchical_file, reset_existing_hierarchy=True)

    rows = client.execute_query(
        """
        CALL { MATCH (c:Chunk) RETURN count(c) AS chunks }
        CALL { MATCH (e:LegalEntity) RETURN count(e) AS entities }
        CALL { MATCH (p:ParentChunk) RETURN count(p) AS verified_articles }
        CALL { MATCH ()-[r:MENTIONS]->() RETURN count(r) AS mentions }
        RETURN chunks, entities, verified_articles, mentions
        """
    )
    return rows[0] if rows else {}


def main() -> None:
    parser = argparse.ArgumentParser(description="Synchronize curated corpus to Neo4j.")
    parser.add_argument("--chunks", type=Path, default=Path("data/processed/chunks.json"))
    parser.add_argument("--kg-cache", type=Path, default=Path("data/processed/kg_extracted.json"))
    parser.add_argument(
        "--hierarchical",
        type=Path,
        default=Path("data/processed/hierarchical_chunks.json"),
    )
    parser.add_argument("--apply", action="store_true", help="Apply changes; default is dry-run.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    chunks = _load_json(args.chunks)
    kg_cache = _load_json(args.kg_cache)

    with Neo4jClient(get_settings()) as client:
        impact = inspect_sync(client, [chunk["evidence_id"] for chunk in chunks])
        logger.info("Sync impact: %s", json.dumps(impact, ensure_ascii=False))
        if not args.apply:
            logger.info("Dry-run only. Pass --apply to mutate Neo4j.")
            return
        result = apply_sync(client, chunks, kg_cache, args.hierarchical)
        logger.info("Post-sync graph: %s", json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
