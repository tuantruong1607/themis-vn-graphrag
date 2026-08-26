# Neo4j Graph Schema

## Phase 1 model

```text
(:Chunk {evidence_id, content, embedding, source_row_ids})
(:LegalEntity {name, normalized_name})
(:LegalAction {name})
(:Condition {description})

(:Chunk)-[:MENTIONS]->(:LegalEntity)
(:LegalEntity)-[:PERMITS]->(:LegalAction)
(:LegalEntity)-[:PROHIBITS]->(:LegalAction)
(:LegalAction)-[:REQUIRES]->(:Condition)
(:Condition)-[:EXCEPTION_TO]->(:Condition)
(:LegalEntity)-[:RELATED_TO]->(:LegalEntity)
```

`Chunk` is the citation unit. `evidence_id` is computed from normalized evidence text, and `source_row_ids` records which dataset rows reference the evidence. `ground_truth_answer` is evaluation-only data and must never be stored in the graph.

## Data invariants

| Object | Invariant |
|---|---|
| `Chunk.evidence_id` | Non-empty and globally unique; stable across re-ingestion of identical normalized text. |
| `Chunk.content` | Original evidence content used for retrieval and citations. |
| `Chunk.embedding` | Generated with a versioned embedding model; vector dimensions match the index. |
| `LegalEntity.normalized_name` | Non-empty, normalized lookup key; unique for Phase 1 entity resolution. |
| Relationship type | Must be one of the six types listed above; unknown relationships are omitted. |

## Required indexes and constraints

Index statements must be idempotent and use the actual embedding dimension configured for the chosen model.

```cypher
CREATE CONSTRAINT chunk_evidence_id_unique IF NOT EXISTS
FOR (chunk:Chunk) REQUIRE chunk.evidence_id IS UNIQUE;

CREATE CONSTRAINT legal_entity_normalized_name_unique IF NOT EXISTS
FOR (entity:LegalEntity) REQUIRE entity.normalized_name IS UNIQUE;

CREATE VECTOR INDEX chunk_embedding_vector IF NOT EXISTS
FOR (chunk:Chunk) ON (chunk.embedding)
OPTIONS {
  indexConfig: {
    `vector.dimensions`: $embedding_dimensions,
    `vector.similarity_function`: 'cosine'
  }
};
```

Parameter substitution in the vector-index statement must be performed by trusted application configuration; it is not a user-supplied query parameter.

## Retrieval projection

All retrievers return only serializable data, never raw Neo4j node objects:

```json
{
  "evidence_id": "sha256:…",
  "content": "…",
  "score": 0.91,
  "source_row_ids": [12, 48],
  "entities": ["…"],
  "relationships": ["PERMITS"]
}
```

## Phase 2 extension

When source metadata is available, add `LawDocument` and `Article` without changing the citation identity of existing chunks:

```text
(:LawDocument)-[:HAS_ARTICLE]->(:Article)-[:HAS_CHUNK]->(:Chunk)
(:Article)-[:REFERENCES|AMENDS|REPLACES]->(:Article)
(:Article)-[:REGULATES]->(:LegalEntity)
```

Add a full-text index only after validating Neo4j version and the source/article fields to search.
