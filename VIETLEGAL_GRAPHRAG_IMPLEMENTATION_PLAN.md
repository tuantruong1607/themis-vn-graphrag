# VietLegal GraphRAG — Agent Implementation Context

> Project brief and execution plan for a Vietnamese legal document QA system using Neo4j GraphRAG, LangGraph, Chainlit, Docker, and measurable evaluation.

## 1. Mission

Build and deploy a portfolio-grade Vietnamese legal QA application that demonstrates practical command of:

- Knowledge graph construction from Vietnamese text.
- Neo4j data modeling, constraints, indexes, vector search, and Cypher traversal.
- GraphRAG retrieval using the official `neo4j-graphrag` Python package.
- Stateful orchestration and conditional routing using LangGraph.
- Citation-grounded generation and refusal when evidence is insufficient.
- Retrieval and answer evaluation based on labeled data rather than subjective demos.
- Dockerized deployment, configuration management, tests, and observability.

The project is developed in two phases:

- **Phase 1 — 26/08/2026 to 27/08/2026:** working baseline and simple public deployment.
- **Phase 2 — 28/08/2026 to 05/09/2026:** larger corpus, adaptive retrieval, stronger evaluation, guardrails, testing, and portfolio release.

The application is a research/portfolio prototype. It must not claim to provide professional legal advice.

## 2. Product definition

### 2.1 Working title

**VietLegal GraphRAG — Vietnamese legal QA with Neo4j, LangGraph, and citation-grounded answers**

### 2.2 Problem statement

Vector-only RAG can retrieve passages that are semantically similar to a question, but may miss evidence when an answer requires:

- Combining multiple conditions or provisions.
- Following relationships between legal concepts.
- Recognizing exceptions to a rule.
- Traversing references between articles or documents.
- Refusing to answer when the corpus contains insufficient evidence.

This system constructs a Neo4j knowledge graph from Vietnamese legal evidence and compares vector-only retrieval with graph-enhanced retrieval. LangGraph selects and coordinates the retrieval path, grades the evidence, generates a grounded answer, and validates citations.

### 2.3 Intended users

- Students or researchers exploring Vietnamese regulations.
- Engineers comparing Vector RAG and GraphRAG.
- Recruiters or interviewers reviewing an AI Engineer portfolio.

### 2.4 Non-goals

- No production legal advice.
- No authentication, payment, or multi-tenant administration.
- No complex frontend application.
- No multi-agent system in Phase 1.
- No model fine-tuning in Phase 1.
- No claim that GraphRAG is better unless the measured results support it.

## 3. Fixed technical decisions

Agents implementing this plan should follow these defaults unless a concrete blocker is found and documented.

| Area | Decision |
|---|---|
| Language | Python 3.11 |
| Graph database | Neo4j AuraDB Free for hosted demo; local Neo4j through Docker Compose for development |
| GraphRAG | Official `neo4j-graphrag` Python package |
| Orchestration | LangGraph `StateGraph` with explicit state and conditional edges |
| UI | Chainlit with a small custom theme; do not build a separate frontend in Phase 1 |
| Hosting | Hugging Face Docker Space for the Chainlit container, connected to AuraDB |
| Configuration | Environment variables through `pydantic-settings`; provide `.env.example` |
| Testing | `pytest` |
| Code quality | Type hints, Ruff, deterministic evaluation seeds |
| Secrets | Never commit credentials or API keys |

Use an API-based LLM and embedding provider in Phase 1 to reduce local deployment complexity. Phase 2 may compare a multilingual local embedding model if resources permit.

Pin all dependency versions after the first successful end-to-end run. `SimpleKGPipeline` currently lives under an experimental namespace, so version drift is a known risk.

## 4. Dataset strategy

### 4.1 Phase 1 dataset

Use the complete Hugging Face dataset:

```text
NamSyntax/Vietnamese-Legal-QA-RAG
```

Dataset page:

```text
https://huggingface.co/datasets/NamSyntax/Vietnamese-Legal-QA-RAG
```

Properties:

- 420 Vietnamese legal QA records.
- Apache-2.0 license.
- Fields: `question`, `ground_truth_context`, `ground_truth_answer`, and `question_type`.
- Question types: `factoid`, `multi-hop`, and `unanswerable`.
- Each record contains one to three gold evidence contexts.

Load it with:

```python
from datasets import load_dataset

dataset = load_dataset(
    "NamSyntax/Vietnamese-Legal-QA-RAG",
    split="train",
)
```

### 4.2 Data leakage rules

- Index `ground_truth_context` only.
- Never insert `ground_truth_answer` into Neo4j or retrieval context.
- Use `ground_truth_answer` only for evaluation.
- Deduplicate evidence contexts before graph construction.
- Compute a stable evidence identifier from normalized text, for example SHA-256.
- Keep a mapping from each evidence ID to the dataset row IDs that reference it.
- Use a fixed random seed for evaluation selection.

### 4.3 Phase 2 dataset

Preferred expansion dataset:

```text
nguyenthanhasia/vn-legal-qa
```

Dataset page:

```text
https://huggingface.co/datasets/nguyenthanhasia/vn-legal-qa
```

It contains:

- 5,330 training questions.
- 592 test questions.
- A legal corpus of approximately 207 MB.
- `law_id`, `article_id`, and article full text.

Access is gated. Request access early. If access is not granted by 28/08/2026, continue Phase 2 with the complete Phase 1 dataset and clearly document the source-metadata limitation.

Do not attempt LLM entity extraction over the entire 207 MB corpus in one run. Vector-index the full feasible corpus, but begin graph extraction with a bounded, reproducible subset. Report the subset-selection procedure.

## 5. Target architecture

### 5.1 Offline ingestion

```text
Hugging Face dataset
    -> normalize and deduplicate evidence
    -> assign stable evidence IDs
    -> split text if required
    -> create embeddings
    -> extract entities and relations
    -> resolve duplicate entities
    -> write chunks, entities, relations, and embeddings to Neo4j
    -> create constraints, full-text indexes, and vector indexes
```

### 5.2 Online query path

```text
Chainlit UI
    -> LangGraph workflow
    -> query classification
    -> retrieval path selection
    -> Neo4j retrieval
    -> evidence grading
    -> answer generation or refusal
    -> citation validation
    -> final answer with evidence IDs and retrieval metadata
```

### 5.3 Phase 1 graph schema

Keep the schema narrow to reduce extraction errors and entity explosion.

```text
(:Chunk {
    evidence_id,
    content,
    embedding,
    source_row_ids
})

(:LegalEntity {
    name,
    normalized_name
})

(:LegalAction {name})
(:Condition {description})

(:Chunk)-[:MENTIONS]->(:LegalEntity)
(:LegalEntity)-[:PERMITS]->(:LegalAction)
(:LegalEntity)-[:PROHIBITS]->(:LegalAction)
(:LegalAction)-[:REQUIRES]->(:Condition)
(:Condition)-[:EXCEPTION_TO]->(:Condition)
(:LegalEntity)-[:RELATED_TO]->(:LegalEntity)
```

The extraction prompt should only use the allowed labels and relationship types. Unknown relationships should be omitted instead of mapped to arbitrary new types.

### 5.4 Phase 2 graph schema

When source document metadata is available, extend the graph with:

```text
(:LawDocument)-[:HAS_ARTICLE]->(:Article)
(:Article)-[:HAS_CHUNK]->(:Chunk)
(:Article)-[:REFERENCES]->(:Article)
(:Article)-[:REGULATES]->(:LegalEntity)
(:Article)-[:AMENDS]->(:Article)
(:Article)-[:REPLACES]->(:Article)
```

## 6. Neo4j implementation requirements

### 6.1 Knowledge graph construction

Use:

```python
from neo4j_graphrag.experimental.pipeline.kg_builder import SimpleKGPipeline
```

Configure:

- Explicit entity types.
- Explicit relationship types.
- A constrained potential schema.
- Entity resolution.
- A stable chunk/evidence ID.
- Cached extraction results.
- Error handling that records failed evidence IDs.

### 6.2 Required indexes and constraints

At minimum:

- Unique constraint on `Chunk.evidence_id`.
- Index or unique constraint on normalized entity name where appropriate.
- Vector index on chunk embeddings.
- Full-text index in Phase 2 for hybrid retrieval.

Index creation must be idempotent.

### 6.3 Phase 1 retrievers

Implement and compare:

1. `VectorRetriever` as the baseline.
2. `VectorCypherRetriever` as graph-enhanced retrieval.

The graph-enhanced retrieval query should return primitive properties, not raw Neo4j node objects. Include:

- Evidence ID.
- Evidence text.
- Vector similarity score.
- Nearby entities and relationships.
- Source metadata where available.

### 6.4 Phase 2 retrievers

Add and compare:

- `HybridRetriever`.
- `HybridCypherRetriever`.
- `Text2CypherRetriever` for structured graph questions.
- Optionally `ToolsRetriever` if it improves routing without duplicating LangGraph responsibilities.

Text2Cypher must use a read-only Neo4j user and additional query validation.

## 7. LangGraph design

### 7.1 Graph state

Use a typed state similar to:

```python
from typing import Literal, TypedDict


class GraphState(TypedDict):
    question: str
    normalized_question: str
    query_type: Literal["factoid", "multi_hop", "structured", "unknown"]
    retrieval_method: str
    retrieved_items: list[dict]
    citations: list[dict]
    answer: str
    grounded: bool
    should_abstain: bool
    retry_count: int
    trace: dict
```

### 7.2 Phase 1 nodes

```text
START
  -> normalize_query
  -> classify_query
  -> vector_graph_retrieve
  -> grade_evidence
       -> generate_answer, when evidence is sufficient
       -> abstain, when evidence is insufficient
  -> validate_citations
       -> finalize, when citations are valid
       -> abstain, when citations are invalid
  -> END
```

Required nodes:

- `normalize_query`
- `classify_query`
- `vector_graph_retrieve`
- `grade_evidence`
- `generate_answer`
- `validate_citations`
- `abstain`
- `finalize`

Use explicit conditional edges. Do not create a multi-agent abstraction around this flow.

### 7.3 Phase 2 workflow

```text
classify_query
  -> factoid: hybrid_retrieve
  -> multi_hop: vector_cypher_retrieve
  -> structured: text2cypher_retrieve

retrieve
  -> grade_evidence
  -> rewrite_query once when evidence is weak
  -> retrieve again
  -> generate_answer
  -> validate_groundedness
  -> validate_citations
  -> finalize or abstain
```

The retry/rewrite loop must have a hard maximum of one retry in the portfolio release.

### 7.4 Trace policy

The application may display:

- Selected route.
- Selected retriever.
- Top-k.
- Number of graph relationships expanded.
- Evidence IDs.
- Per-node latency.
- Sanitized generated Cypher in Phase 2.

Do not display private chain-of-thought or hidden LLM reasoning.

## 8. Answer and citation contract

The final response object should contain:

```json
{
  "answer": "...",
  "citations": [
    {
      "evidence_id": "...",
      "quote": "...",
      "source": "..."
    }
  ],
  "retrieval": {
    "method": "vector_cypher",
    "top_k": 5,
    "latency_ms": 0
  },
  "abstained": false
}
```

Rules:

- Every material factual claim should be supported by at least one returned evidence item.
- Citations must reference evidence actually supplied to the generation model.
- Never invent a law number, article number, URL, or evidence ID.
- If evidence is insufficient, return a clear refusal such as: `Không tìm thấy đủ căn cứ trong bộ tài liệu hiện có để trả lời câu hỏi này.`
- Display a disclaimer that the application is a research prototype and not professional legal advice.

## 9. Evaluation plan

### 9.1 Phase 1 benchmark

Create a fixed 60-question evaluation set:

- 20 `factoid`.
- 20 `multi-hop`.
- 20 `unanswerable`.

Store selected dataset row IDs in:

```text
evaluation/test_ids.json
```

Compare:

```text
VectorRetriever
vs
VectorCypherRetriever
```

Required metrics:

- `Hit@3`: at least one gold evidence item appears in the top three results.
- `Hit@5`.
- `All-required-context@5`: all gold contexts for a multi-hop item appear in the top five.
- Citation hit rate.
- Abstention accuracy for unanswerable questions.
- Mean and p95 retrieval latency.

Save raw results as JSON or JSONL and generate a Markdown summary table.

### 9.2 Phase 2 benchmark

Run the complete 420-question benchmark when cost and runtime permit.

Compare:

```text
Vector-only
vs Hybrid
vs Vector + graph expansion
vs Adaptive LangGraph GraphRAG
```

Add:

- Recall@k.
- MRR.
- Citation precision and recall.
- Answer correctness.
- Groundedness.
- Estimated LLM/embedding cost.
- End-to-end latency.

GraphRAG does not need to win every metric. Report negative results and analyze likely causes, such as weak entity extraction, noisy graph expansion, or missing source metadata.

## 10. UX/UI plan

Use Chainlit. The goal is a polished technical demo, not original product design.

### 10.1 Required UI elements

- Welcome screen with project purpose and disclaimer.
- Three example questions: factoid, multi-hop, and unanswerable.
- Chat answer with numbered citation chips.
- Expandable evidence sections.
- Expandable `Retrieval details` containing route, retriever, top-k, graph hops, and latency.
- Loading status for classification, retrieval, validation, and generation.
- A small settings panel for retrieval mode and top-k in Phase 2.

### 10.2 Visual direction

- Use a restrained dark/light theme inspired by Perplexity, Linear, or modern documentation tools.
- Use Chainlit theme variables and a small custom stylesheet.
- Do not copy proprietary logos, brand names, text, or licensed assets.
- Avoid spending more than two hours on Phase 1 UI.

## 11. Deployment design

### 11.1 Development

Provide Docker Compose for:

```text
app + local Neo4j
```

### 11.2 Public demo

Use:

```text
Hugging Face Docker Space
    -> Chainlit container on port 7860
    -> Neo4j AuraDB Free through neo4j+s
```

Store these as Space Secrets:

- `NEO4J_URI`
- `NEO4J_USERNAME`
- `NEO4J_PASSWORD`
- LLM API key
- Embedding API key, if separate

Do not build or ingest the full graph every time the public container restarts. Ingestion is a separate administrative command.

AuraDB Free may auto-pause after inactivity. Verify and resume it before a live interview or demo.

## 12. Repository structure

```text
vietlegal-graphrag/
├── app/
│   ├── config.py
│   ├── state.py
│   ├── workflow.py
│   ├── nodes/
│   │   ├── classify.py
│   │   ├── retrieve.py
│   │   ├── grade.py
│   │   ├── generate.py
│   │   └── validate.py
│   ├── retrieval/
│   │   ├── vector.py
│   │   ├── vector_cypher.py
│   │   ├── hybrid.py
│   │   └── text2cypher.py
│   └── ui.py
├── ingestion/
│   ├── load_dataset.py
│   ├── normalize.py
│   ├── build_kg.py
│   └── create_indexes.py
├── evaluation/
│   ├── test_ids.json
│   ├── run_retrieval_eval.py
│   ├── run_answer_eval.py
│   └── reports/
├── tests/
├── public/
│   ├── stylesheet.css
│   └── theme.json
├── docs/
│   ├── architecture.md
│   └── graph-schema.md
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example
└── README.md
```

## 13. Phase 1 schedule — 26/08/2026 to 27/08/2026

Expected effort: 8–10 focused hours per day.

### 13.1 Day 1 — 26/08/2026

#### Block A — Environment, repository, and Neo4j

- Create repository structure.
- Configure Python 3.11 and dependency management.
- Create AuraDB Free instance.
- Add settings model and `.env.example`.
- Verify local and AuraDB connections.

#### Block B — Dataset and normalization

- Load all 420 records.
- Normalize and deduplicate evidence.
- Generate stable evidence IDs.
- Persist a local processed manifest.
- Generate the fixed 60-question evaluation selection.

#### Block C — Graph construction

- Create constraints and vector index.
- Configure `SimpleKGPipeline` with the Phase 1 schema.
- Build the KG with caching and failure logging.
- Verify node/relationship counts.
- Run manual Cypher queries against sample entities.

#### Block D — Retrieval baseline

- Implement `VectorRetriever`.
- Implement `VectorCypherRetriever`.
- Verify citations and primitive result formatting.
- Test at least five factoid and five multi-hop questions.

#### Learning lane

Complete one GraphAcademy course certificate aligned with the project:

- `Neo4j & GenerativeAI Fundamentals`, or
- `Constructing Knowledge Graphs with Neo4j GraphRAG for Python`.

#### Day 1 exit criteria

- Dataset processed reproducibly.
- Neo4j contains chunks, embeddings, entities, and relationships.
- Both baseline retrievers return evidence.
- At least ten manual queries work.

### 13.2 Day 2 — 27/08/2026

#### Block A — LangGraph workflow

- Implement typed state.
- Implement all Phase 1 nodes.
- Add conditional routing and refusal path.
- Collect trace metadata.

#### Block B — Chainlit UI

- Add welcome screen, example prompts, answer rendering, citations, and retrieval details.
- Apply a small custom theme.
- Keep UI effort below two hours.

#### Block C — Evaluation

- Run the 60-question benchmark.
- Save raw outputs.
- Generate comparison table for vector-only and vector+graph.
- Record failure cases and observations.

#### Block D — Docker and public deployment

- Build the container.
- Run locally from a clean environment.
- Deploy Chainlit to a Hugging Face Docker Space.
- Configure secrets.
- Verify the live URL and Aura connection.

#### Block E — Portfolio packaging

- README with architecture, graph schema, benchmark, setup, screenshots, limitations, and certificate link.
- Record a two-minute demo.
- Add an explicit legal disclaimer.

#### Phase 1 definition of done

- `docker build` succeeds.
- Local app and public demo both work.
- Neo4j holds a real KG and vector index.
- LangGraph uses conditional routing.
- Answers include evidence citations.
- The application refuses unsupported questions.
- Vector-only and GraphRAG results are compared quantitatively.
- README, architecture diagram, demo video, and course certificate are available.

## 14. Phase 2 schedule — 28/08/2026 to 05/09/2026

### 28/08 — Data and graph schema v2

- Confirm access to the larger legal corpus.
- Introduce `LawDocument`, `Article`, and article-level citation metadata.
- Define a reproducible bounded subset for LLM graph extraction.
- Update data documentation and limitations.

Deliverable: source-aware graph model and data selection manifest.

### 29/08 — Production-like ingestion

- Batch processing.
- Retry with exponential backoff.
- Extraction cache.
- Checkpoints and resume.
- Idempotent graph writes.
- Failure manifest.
- Token, time, and estimated cost logging.

Deliverable: resumable ingestion pipeline.

### 30/08 — Advanced retrieval

- Add hybrid retrieval and full-text index.
- Add `HybridCypherRetriever`.
- Add safe `Text2CypherRetriever` prototype.
- Standardize retriever output schema.

Deliverable: common retriever interface and comparison notebook/script.

### 31/08 — Adaptive LangGraph

- Route queries between hybrid, vector+graph, and Text2Cypher.
- Add query decomposition for multi-hop questions.
- Add one controlled query-rewrite retry.
- Add fallback retrieval.
- Add conversation checkpoint using `thread_id`.

Deliverable: adaptive workflow with reproducible traces.

### 01/09 — Guardrails and grounded citations

- Read-only Neo4j user for Text2Cypher.
- Reject mutating Cypher operations.
- Require a result limit and query timeout.
- Validate that cited evidence was retrieved.
- Add legal disclaimer and prompt-injection tests.

Deliverable: safe structured-query branch and citation validator.

### 02/09 — Full evaluation and ablation

- Run the largest affordable evaluation set, preferably all 420 Phase 1 examples.
- Compare vector, hybrid, graph-enhanced, and adaptive retrieval.
- Generate charts/tables and failure analysis.

Deliverable: reproducible evaluation report.

### 03/09 — Engineering quality and certification attempt

- Unit tests for routing, normalization, evidence grading, and citation validation.
- Integration tests for Neo4j retrieval.
- Structured JSON logging and request IDs.
- Ruff and GitHub Actions.
- Attempt Neo4j Certified Professional on this date if ready, leaving time for the 24-hour retake delay.

Deliverable: passing CI and first certification attempt.

### 04/09 — Deployment hardening and documentation

- Rebuild from a clean clone.
- Validate secrets and deployment configuration.
- Re-run smoke tests against public deployment.
- Update diagrams, architecture decisions, and known limitations.
- Retake certification if needed and eligible.

Deliverable: stable release candidate.

### 05/09 — Portfolio release

- Run final evaluation.
- Create GitHub release `v1.0.0`.
- Record a three-to-four-minute technical demo.
- Add CV bullet and LinkedIn-ready project summary.
- Verify every public link.

Deliverable: final portfolio release.

## 15. Security and reliability requirements

- Never expose credentials in logs, screenshots, README, or client-side code.
- Use TLS connection URI for AuraDB.
- Text2Cypher must run read-only.
- Reject Cypher containing mutating operations such as `CREATE`, `MERGE`, `DELETE`, `SET`, `DROP`, `LOAD CSV`, or unrestricted `CALL`.
- Require a result `LIMIT` and enforce timeout.
- Cap LangGraph retries.
- Record but do not expose internal model reasoning.
- All administrative ingestion/reset commands must be separate from the public query path.

## 16. Logging and observability

Record per request:

- Request ID.
- Query type.
- Selected retriever.
- Top-k.
- Retrieved evidence IDs.
- Number of expanded entities/relationships.
- Per-node latency.
- Total latency.
- Whether the system abstained.
- Error category.
- Estimated model usage when available.

Logs must be structured JSON in Phase 2. User questions should not be persisted unnecessarily.

## 17. Testing requirements

Minimum unit tests:

- Evidence text normalization is deterministic.
- Evidence IDs are stable.
- Query router returns a supported route.
- Citation validator rejects missing evidence IDs.
- Citation validator accepts retrieved evidence IDs.
- Refusal path activates on empty/weak evidence.
- Cypher safety validator rejects mutating statements.
- Retry count never exceeds the configured maximum.

Minimum integration tests:

- Neo4j connection health.
- Vector index query returns a correctly formatted result.
- VectorCypher query returns graph context.
- One complete LangGraph invocation reaches `finalize`.
- One unsupported question reaches `abstain`.

## 18. Agent working rules

An implementation agent should:

1. Preserve the two-phase scope and prioritize Phase 1 completion over Phase 2 features.
2. Keep the UI thin and spend engineering effort on retrieval, evaluation, and reliability.
3. Build a working vertical slice before adding advanced retrievers.
4. Use measured results and retain raw evaluation outputs.
5. Pin versions only after the initial integration works.
6. Keep ingestion idempotent and never wipe a broad database target without explicit confirmation.
7. Document any deviation from this plan in the README or an architecture decision record.
8. Avoid placeholders in final committed implementation. If a feature is unfinished, mark it clearly as planned rather than presenting it as working.
9. Do not claim GraphRAG superiority without an A/B benchmark.
10. Keep commits small and aligned to milestones such as `data`, `kg`, `retrieval`, `langgraph`, `evaluation`, and `deploy`.

## 19. Risk register

| Risk | Mitigation |
|---|---|
| KG extraction consumes too much time/API budget | Constrain schema, cache outputs, process bounded batches, record failures |
| Too many duplicate/noisy entities | Normalize names, enable entity resolution, inspect top-degree nodes |
| GraphRAG underperforms vector-only | Report honestly; analyze extraction quality and graph expansion noise |
| Text2Cypher generates unsafe/invalid queries | Keep out of Phase 1; use read-only credentials, validation, limit, timeout, fallback |
| Dataset lacks document/article metadata | Use stable evidence IDs in Phase 1; solve with source-aware corpus in Phase 2 |
| AuraDB is paused before demo | Resume and run smoke test before sharing/interview |
| Dependency APIs change | Lock a tested set of versions and document them |
| UI consumes implementation time | Use Chainlit and cap Phase 1 UI work at two hours |
| Public deployment rebuilds the KG | Separate ingestion from application startup |

## 20. Final portfolio evidence

The final repository must visibly prove the following:

- A graph schema designed for the domain.
- Neo4j constraints, indexes, vector search, and Cypher traversal.
- A real KG generated from Vietnamese evidence.
- LangGraph conditional routing and controlled fallback.
- Citation validation and abstention.
- Vector-only versus GraphRAG benchmark.
- Docker and public deployment.
- Tests, logs, and failure analysis.
- Neo4j GraphAcademy certificate and, if achieved, Neo4j Certified Professional.

Suggested CV bullet:

> Built and deployed a Vietnamese legal GraphRAG assistant using Neo4j, LangGraph, and Chainlit; constructed a knowledge graph from unstructured legal evidence, implemented adaptive vector/graph retrieval with citation validation, and benchmarked retrieval, multi-hop coverage, and abstention against vector-only RAG.

## 21. Reference documentation

- Neo4j GraphRAG Python API: <https://neo4j.com/docs/neo4j-graphrag-python/current/api.html>
- Neo4j GraphRAG retrievers: <https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_rag.html>
- Neo4j KG Builder: <https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html>
- LangGraph graph API: <https://langchain-ai.github.io/langgraph/how-tos/state-model/>
- Chainlit LangGraph integration: <https://docs.chainlit.io/integrations/langchain>
- Chainlit custom CSS: <https://docs.chainlit.io/customisation/custom-css>
- Neo4j Aura: <https://neo4j.com/docs/aura/>
- Hugging Face Docker Spaces: <https://huggingface.co/docs/hub/main/spaces-sdks-docker>
- Neo4j certifications: <https://graphacademy.neo4j.com/certifications>

