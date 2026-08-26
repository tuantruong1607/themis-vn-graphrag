# VietLegal GraphRAG — Product Requirements

## 1. Purpose and scope

VietLegal GraphRAG is a Vietnamese legal-document question-answering research prototype. It retrieves evidence from an approved corpus, expands useful legal relationships in Neo4j, and returns an answer grounded in cited evidence.

### In scope — Phase 1

- Ingest and deduplicate the evidence contexts from `NamSyntax/Vietnamese-Legal-QA-RAG`.
- Store chunks, embeddings, entities, and constrained relations in Neo4j.
- Compare vector-only retrieval with vector retrieval plus graph expansion.
- Route a question through a LangGraph workflow, generate a cited answer, and abstain when evidence is insufficient.
- Offer a small Chainlit demo and an administrative ingestion command.
- Produce a reproducible 60-question retrieval benchmark.

### Explicitly out of scope — Phase 1

- Professional legal advice or a guarantee of legal correctness.
- Authentication, accounts, multi-tenancy, billing, and conversation retention.
- Automatic corpus ingestion at application startup.
- Text-to-Cypher and free-form database writes from user input.
- Claims that GraphRAG outperforms vector RAG without benchmark evidence.

## 2. Users and primary jobs

| User | Job to be done | Successful outcome |
|---|---|---|
| Student / researcher | Find supporting legal evidence for a Vietnamese question | Receives a concise answer with inspectable evidence IDs and quotes. |
| AI engineer | Compare vector and graph-enhanced retrieval | Can reproduce metrics, traces, and raw result files. |
| Reviewer / recruiter | Assess the engineering quality of the project | Can run the application, inspect architecture, and understand limitations. |

## 3. Input and output contracts

### Accepted input

- A UTF-8 Vietnamese natural-language question, 1–2,000 characters after trimming.
- Optional request settings: `retrieval_mode` (`vector`, `vector_cypher`, or `adaptive` when available) and `top_k` (1–10).
- Empty, oversized, or unsupported inputs are rejected before model or database work begins.

### Required response behavior

- Return only claims supported by retrieved evidence.
- Cite each material claim with an evidence ID that was actually provided to the generator.
- Return an explicit abstention when retrieved evidence is absent, weak, or fails citation validation.
- Always display that the product is a research prototype, not professional legal advice.

## 4. Service-level objectives

These are initial production targets for the public demo after warm-up. They should be measured from structured logs and revised after the first 60-question benchmark.

| Area | SLO / guardrail | Measurement |
|---|---:|---|
| Availability | >= 99% successful, non-validation requests per rolling 30 days | HTTP/application request outcome |
| Retrieval latency | p95 <= 2.5 s | from retriever start to formatted evidence |
| End-to-end latency | p95 <= 12 s | from validated input to final response |
| Citation validity | >= 99% of non-abstained responses cite only retrieved evidence | citation validator results |
| Abstention safety | >= 90% accuracy on fixed unanswerable benchmark | evaluation report |
| Retrieval quality | Hit@5 >= vector-only baseline; no unqualified GraphRAG superiority claim | fixed evaluation set |
| Request cost | record estimated cost for 100% of LLM/embedding calls; target <= USD 0.03/request | provider usage + model price configuration |
| Data durability | zero duplicate `Chunk.evidence_id` records | daily integrity query / ingestion result |

SLO breaches are not silently hidden: logs record them, the UI continues to return a safe abstention where possible, and releases that materially regress the benchmark are blocked.

## 5. Functional acceptance criteria

1. The same normalized evidence text always produces the same SHA-256-based evidence ID.
2. Ingestion can be re-run without duplicate chunks or destructive database resets.
3. Both `vector` and `vector_cypher` return primitive, serializable evidence objects.
4. The workflow reaches either `finalize` or `abstain`; it never returns a partial answer.
5. A citation whose evidence ID was not retrieved causes abstention.
6. The fixed evaluation run saves raw JSON/JSONL outputs and a Markdown report.
7. A deployment health check verifies configuration and Neo4j connectivity without exposing secrets.

## 6. Risks and treatment

| Risk | Likelihood | Impact | Mitigation | Owner signal |
|---|---|---|---|---|
| LLM KG extraction is slow or expensive | Medium | High | Bounded batches, cache, checkpoint/resume, cost logging | batch duration/cost threshold |
| Entity extraction creates noisy graph edges | High | Medium | Narrow labels/relations, entity normalization, degree inspection, vector baseline comparison | evaluation regression |
| Graph expansion degrades retrieval | Medium | Medium | Keep vector baseline, cap hops/results, report negative results | Hit@k and latency report |
| Neo4j Aura is unavailable or paused | Medium | High | Connection health check, operational runbook, graceful abstention | health-check failure |
| Unsupported answer is presented as fact | Medium | High | evidence grading, required citation validation, explicit abstention | invalid citation or low grade |
| Credential leak | Low | Critical | environment-only secrets, CI secret scan, least privilege, rotation runbook | secret scanner / incident |
| Provider latency or outage | Medium | Medium | timeouts, structured errors, safe fallback response | p95/error-rate alert |
| Dataset license/source limitations | Low | High | track source, license, row IDs, and corpus limitations in documentation | release checklist |

## 7. Release gates

A release is eligible for the public demo only when configuration validation, unit tests, integration smoke tests, the fixed benchmark, container build, and secret scan pass. Any regression in citation validity or unanswerable abstention must be reviewed before promotion.
