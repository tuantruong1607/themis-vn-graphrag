# Architecture

## System context

```text
                Administrative path (offline)
Hugging Face dataset -> normalize/deduplicate -> KG builder -> Neo4j
                                  |                    |
                           manifests/cache         indexes/embeddings

                 Public query path (online)
User -> Chainlit -> LangGraph -> Neo4j retriever -> evidence grader
                    |                                  |
                    +-> answer generator -> citation validator -> response / abstain
```

The offline ingestion path and online public query path are deliberately separate. The public application never performs graph construction or schema resets.

## Runtime components

| Component | Responsibility | Boundary |
|---|---|---|
| Chainlit UI (`app/ui.py`) | Input validation, answer/evidence rendering, disclaimer | No direct Cypher or secret exposure |
| LangGraph workflow (`app/workflow.py`) | Deterministic state transitions, routing, trace collection | No persistent chain-of-thought |
| Retrievers (`app/retrieval/`) | Query Neo4j and format primitive evidence items | Read-only database access |
| Neo4j | Chunks, embeddings, entities, relations, constraints and indexes | Transaction and query time limits |
| LLM / embedding provider | Classification, extraction, answer generation, embeddings | API credentials server-side only |
| Ingestion commands (`ingestion/`) | Dataset processing, KG construction, indexes and manifests | Administrative credentials only |
| Evaluation (`evaluation/`) | Fixed benchmark execution and reporting | Never inserts ground-truth answers into retrieval corpus |

## Online workflow

```text
START -> normalize_query -> classify_query -> retrieve -> grade_evidence
  sufficient -> generate_answer -> validate_citations -> finalize -> END
  insufficient / invalid -------------------------------> abstain -> END
```

`retrieve` selects the configured retriever in Phase 1. Phase 2 may conditionally route factoid, multi-hop, and structured questions, but each branch must return the common evidence-item shape defined in the API contract.

## Reliability and failure behavior

- Validate configuration once at process startup and expose a health endpoint/check suitable for deployment.
- Give database and provider calls bounded timeouts; never retry indefinitely.
- Treat unavailable Neo4j, malformed retriever output, low-quality evidence, or failed citation validation as a safe abstention, with a request ID for support.
- Log per-node latency, selected route, retriever, result count, evidence IDs, outcome, and sanitized error category in JSON.
- Do not log passwords, API keys, raw hidden reasoning, or unnecessary user-question history.

## Deployment topology

```text
Docker container (Chainlit, port 7860)
   -> TLS (`neo4j+s`) -> Neo4j AuraDB in public deployment
   -> provider HTTPS APIs

Docker Compose in development
   -> app container + local Neo4j container
```

The exact same application image is promoted through local, staging, and production; only configuration and secrets differ. Ingestion is run as a separate one-off administrative job.

## Security boundaries

- Application database user: read-only for query serving.
- Ingestion database user: scoped write permission, used only by administrative commands.
- Secrets come from environment variables or the hosting platform's secret store and are never baked into images.
- Future Text2Cypher must be behind a separate read-only credential, mutating-keyword validation, a query timeout, and a result `LIMIT`.
