"""Build Knowledge Graph and vector embeddings in Neo4j from processed chunks.

Phase 1 Schema:
- Nodes: Chunk, LegalEntity, LegalAction, Condition
- Relationships:
  (:Chunk)-[:MENTIONS]->(:LegalEntity)
  (:LegalEntity)-[:PERMITS]->(:LegalAction)
  (:LegalEntity)-[:PROHIBITS]->(:LegalAction)
  (:LegalAction)-[:REQUIRES]->(:Condition)
  (:Condition)-[:EXCEPTION_TO]->(:Condition)
  (:LegalEntity)-[:RELATED_TO]->(:LegalEntity)

Caching:
- Extraction results are cached to data/processed/kg_extracted.json to avoid
  redundant LLM API calls and costs.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.core.embeddings import EmbeddingsClient
from app.core.llm import LLMClient
from app.core.neo4j_client import Neo4jClient
from app.utils.vietnamese import normalize_vietnamese_text
from ingestion.create_indexes import setup_indexes_and_constraints

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.build_kg")

DEFAULT_CHUNKS_FILE = Path("data/processed/chunks.json")
DEFAULT_KG_CACHE_FILE = Path("data/processed/kg_extracted.json")

ALLOWED_RELATIONSHIPS = {
    "MENTIONS",
    "PERMITS",
    "PROHIBITS",
    "REQUIRES",
    "EXCEPTION_TO",
    "RELATED_TO",
}

KG_EXTRACTION_SYSTEM_PROMPT = """Bạn là chuyên gia trích xuất đồ thị tri thức pháp luật Việt Nam (Knowledge Graph Extractor).

NHIỆM VỤ: Trích xuất các thực thể pháp lý và mối quan hệ chính xác từ đoạn văn bản luật được cung cấp.

CHỈ ĐƯỢC DÙNG CÁC LABEL THỰC THỂ SAU:
1. LegalEntity: Đối tượng, chủ thể, cơ quan, tổ chức, cá nhân pháp lý (ví dụ: "Bộ Tài nguyên và Môi trường", "Chủ dự án đầu tư", "Cá nhân", "Tổ chức sản xuất", "Doanh nghiệp nhập khẩu").
2. LegalAction: Hành vi, nghĩa vụ, quyền hạn hoặc thủ tục pháp lý (ví dụ: "Cấp giấy phép môi trường", "Đăng ký môi trường", "Xả chất thải", "Bồi thường thiệt hại").
3. Condition: Điều kiện, yêu cầu hoặc trường hợp áp dụng (ví dụ: "Có phát sinh chất thải nguy hại", "Gây ô nhiễm môi trường", "Sản xuất kinh doanh dịch vụ").

CHỈ ĐƯỢC DÙNG CÁC QUAN HỆ SAU:
- MENTIONS: Chunk nhắc đến LegalEntity
- PERMITS: LegalEntity ĐƯỢC PHÉP / CÓ QUYỀN thực hiện LegalAction
- PROHIBITS: LegalEntity BỊ CẤM thực hiện LegalAction
- REQUIRES: LegalAction BẮT BUỘC CÓ Condition
- EXCEPTION_TO: Condition này là NGOẠI LỆ CỦA Condition khác
- RELATED_TO: LegalEntity có liên hệ với LegalEntity khác

ĐỊNH DẠNG JSON ĐẦU RA BẮT BUỘC:
{
  "entities": [
    {"name": "tên thực thể", "type": "LegalEntity | LegalAction | Condition"}
  ],
  "relationships": [
    {"source": "tên nguồn", "target": "tên đích", "type": "PERMITS | PROHIBITS | REQUIRES | EXCEPTION_TO | RELATED_TO"}
  ]
}
BỎ QUA các quan hệ không rõ ràng hoặc nằm ngoài danh sách cho phép."""


def extract_kg_from_chunk(chunk_content: str, llm_client: LLMClient) -> dict[str, Any]:
    """Extract entities and relations from a single legal text chunk."""
    prompt = f"Văn bản pháp luật:\n{chunk_content}\n\nTrích xuất JSON:"
    res = llm_client.extract_structured(prompt=prompt, system_prompt=KG_EXTRACTION_SYSTEM_PROMPT)

    raw_entities = res.get("entities", [])
    raw_relationships = res.get("relationships", [])

    # Sanitize and validate entities
    sanitized_entities: list[dict[str, str]] = []
    seen_entity_names: set[str] = set()

    for ent in raw_entities:
        name = normalize_vietnamese_text(str(ent.get("name", "")))
        e_type = str(ent.get("type", "LegalEntity")).strip()
        if e_type not in {"LegalEntity", "LegalAction", "Condition"}:
            e_type = "LegalEntity"

        if name and name.lower() not in seen_entity_names:
            seen_entity_names.add(name.lower())
            sanitized_entities.append({
                "name": name,
                "normalized_name": name.lower(),
                "type": e_type,
            })

    # Sanitize and validate relationships
    sanitized_relationships: list[dict[str, str]] = []
    for rel in raw_relationships:
        src = normalize_vietnamese_text(str(rel.get("source", "")))
        tgt = normalize_vietnamese_text(str(rel.get("target", "")))
        r_type = str(rel.get("type", "")).strip().upper()

        if src and tgt and r_type in ALLOWED_RELATIONSHIPS:
            sanitized_relationships.append({
                "source": src,
                "target": tgt,
                "type": r_type,
            })

    return {
        "entities": sanitized_entities,
        "relationships": sanitized_relationships,
    }


def extract_all_chunks(
    chunks: list[dict[str, Any]],
    cache_file: Path = DEFAULT_KG_CACHE_FILE,
    llm_client: LLMClient | None = None,
    limit: int | None = None,
    max_workers: int = 10,
) -> dict[str, dict[str, Any]]:
    """Extract entities & relations for all chunks, with concurrent execution & caching."""
    cached_data: dict[str, dict[str, Any]] = {}
    if cache_file.exists():
        try:
            with open(cache_file, encoding="utf-8") as f:
                cached_data = json.load(f)
            logger.info("Loaded %d extracted chunks from cache '%s'.", len(cached_data), cache_file)
        except Exception as exc:
            logger.warning("Could not read KG cache (%s); re-extracting", exc)
            cached_data = {}

    target_chunks = chunks[:limit] if limit else chunks
    missing_chunks = [c for c in target_chunks if c["evidence_id"] not in cached_data]

    if missing_chunks:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import threading

        logger.info(
            "Extracting KG for %d missing chunks using %d threads...",
            len(missing_chunks),
            max_workers,
        )
        llm = llm_client or LLMClient()
        lock = threading.Lock()
        completed_count = 0

        def _process_chunk(chunk_item: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            ev_id = chunk_item["evidence_id"]
            content = chunk_item["content"]
            extracted = extract_kg_from_chunk(content, llm)
            return ev_id, extracted

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_chunk = {executor.submit(_process_chunk, c): c for c in missing_chunks}
            for future in as_completed(future_to_chunk):
                ev_id, extracted = future.result()
                with lock:
                    cached_data[ev_id] = extracted
                    completed_count += 1
                    if completed_count % 10 == 0 or completed_count == len(missing_chunks):
                        logger.info("Extracted %d/%d chunks...", completed_count, len(missing_chunks))
                        cache_file.parent.mkdir(parents=True, exist_ok=True)
                        with open(cache_file, "w", encoding="utf-8") as f:
                            json.dump(cached_data, f, ensure_ascii=False, indent=2)

    return cached_data


def ingest_chunks_and_kg_to_neo4j(
    chunks: list[dict[str, Any]],
    kg_data: dict[str, dict[str, Any]],
    neo4j_client: Neo4jClient,
    embeddings_client: EmbeddingsClient,
    batch_size: int = 50,
) -> None:
    """Ingest chunks, vector embeddings, and KG nodes/relations into Neo4j."""
    logger.info("1. Generating embeddings for %d chunks...", len(chunks))
    contents = [c["content"] for c in chunks]
    embeddings = embeddings_client.embed_documents(contents)

    for chunk, emb in zip(chunks, embeddings):
        chunk["embedding"] = emb

    logger.info("2. Ingesting Chunk nodes into Neo4j in batches of %d...", batch_size)
    ingest_chunks_cypher = """
    UNWIND $batch AS row
    MERGE (c:Chunk {evidence_id: row.evidence_id})
    SET c.content = row.content,
        c.source_row_ids = row.source_row_ids,
        c.embedding = row.embedding
    """

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        neo4j_client.execute_query(ingest_chunks_cypher, parameters={"batch": batch})
        logger.info("Ingested chunks %d to %d.", i, min(i + batch_size, len(chunks)))

    logger.info("3. Ingesting Knowledge Graph entities and relationships...")

    ingest_kg_cypher = """
    UNWIND $items AS item
    MATCH (c:Chunk {evidence_id: item.evidence_id})

    // Create Entities
    FOREACH (ent IN item.entities |
      MERGE (e:LegalEntity {normalized_name: ent.normalized_name})
      ON CREATE SET e.name = ent.name, e.entity_type = ent.type
      MERGE (c)-[:MENTIONS]->(e)
    )
    """

    kg_items = []
    for chunk in chunks:
        ev_id = chunk["evidence_id"]
        extracted = kg_data.get(ev_id, {"entities": [], "relationships": []})
        kg_items.append({
            "evidence_id": ev_id,
            "entities": extracted.get("entities", []),
        })

    for i in range(0, len(kg_items), batch_size):
        batch = kg_items[i : i + batch_size]
        neo4j_client.execute_query(ingest_kg_cypher, parameters={"items": batch})

    logger.info("4. Ingesting Entity-to-Entity relationships...")
    ingest_rel_cypher = """
    UNWIND $rels AS rel
    MATCH (s:LegalEntity {normalized_name: rel.source_norm})
    MATCH (t:LegalEntity {normalized_name: rel.target_norm})
    CALL apoc.create.relationship(s, rel.rel_type, {}, t) YIELD rel AS r
    RETURN count(r)
    """
    # Standard cypher fallback if APOC is not present:
    rel_statements = {
        "PERMITS": "UNWIND $rels AS r MATCH (s:LegalEntity {normalized_name: r.source_norm}), (t:LegalEntity {normalized_name: r.target_norm}) MERGE (s)-[:PERMITS]->(t)",
        "PROHIBITS": "UNWIND $rels AS r MATCH (s:LegalEntity {normalized_name: r.source_norm}), (t:LegalEntity {normalized_name: r.target_norm}) MERGE (s)-[:PROHIBITS]->(t)",
        "REQUIRES": "UNWIND $rels AS r MATCH (s:LegalEntity {normalized_name: r.source_norm}), (t:LegalEntity {normalized_name: r.target_norm}) MERGE (s)-[:REQUIRES]->(t)",
        "EXCEPTION_TO": "UNWIND $rels AS r MATCH (s:LegalEntity {normalized_name: r.source_norm}), (t:LegalEntity {normalized_name: r.target_norm}) MERGE (s)-[:EXCEPTION_TO]->(t)",
        "RELATED_TO": "UNWIND $rels AS r MATCH (s:LegalEntity {normalized_name: r.source_norm}), (t:LegalEntity {normalized_name: r.target_norm}) MERGE (s)-[:RELATED_TO]->(t)",
    }

    by_rel_type: dict[str, list[dict[str, str]]] = {k: [] for k in rel_statements}
    for chunk in chunks:
        ev_id = chunk["evidence_id"]
        extracted = kg_data.get(ev_id, {})
        for r in extracted.get("relationships", []):
            r_type = r.get("type", "")
            if r_type in by_rel_type:
                by_rel_type[r_type].append({
                    "source_norm": r["source"].lower(),
                    "target_norm": r["target"].lower(),
                })

    for r_type, rel_list in by_rel_type.items():
        if rel_list:
            stmt = rel_statements[r_type]
            neo4j_client.execute_query(stmt, parameters={"rels": rel_list})
            logger.info("Created %d '[:%s]' relationships.", len(rel_list), r_type)

    logger.info("Knowledge Graph construction complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Knowledge Graph and vector embeddings in Neo4j.")
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_FILE, help="Path to chunks.json.")
    parser.add_argument("--cache", type=Path, default=DEFAULT_KG_CACHE_FILE, help="Path to kg_extracted.json cache.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of chunks for testing.")
    parser.add_argument("--skip-indexes", action="store_true", help="Skip index/constraint creation.")
    args = parser.parse_args()

    settings = get_settings()
    neo4j_client = Neo4jClient(settings=settings)
    embeddings_client = EmbeddingsClient(settings=settings)
    llm_client = LLMClient(settings=settings)

    if not args.skip_indexes:
        setup_indexes_and_constraints(client=neo4j_client)

    with open(args.chunks, encoding="utf-8") as f:
        chunks = json.load(f)

    logger.info("Loaded %d chunks for KG construction.", len(chunks))

    kg_data = extract_all_chunks(
        chunks=chunks,
        cache_file=args.cache,
        llm_client=llm_client,
        limit=args.limit,
    )

    ingest_chunks_and_kg_to_neo4j(
        chunks=chunks[: args.limit] if args.limit else chunks,
        kg_data=kg_data,
        neo4j_client=neo4j_client,
        embeddings_client=embeddings_client,
    )


if __name__ == "__main__":
    main()
