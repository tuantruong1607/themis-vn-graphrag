# Themis VietLegal GraphRAG

> Evidence-grounded Vietnamese legal research assistant powered by GraphRAG, Neo4j and LangGraph.

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=next.js&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Neo4j](https://img.shields.io/badge/Neo4j-GraphRAG-008CC1?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Themis is a research prototype for Vietnamese environmental-law questions. It combines vector retrieval, graph context, conversational memory and citation validation into one API and an interactive Next.js demo.

## Why this project

Legal QA is not only about generating a fluent answer. A useful answer must be traceable to the right legal text, disclose uncertainty and avoid inventing numbers or citations. Themis is designed around those constraints:

- **Grounded answers** with evidence IDs and official-source metadata.
- **Measured retrieval**: vector search is the default; graph expansion over Neo4j is experimental and currently scores lower.
- **Safe abstention** when the corpus does not support a reliable answer.
- **Vietnamese PII protection** for identifiers, phone numbers and tax codes.
- **Multi-turn memory** for session context and reusable case facts.

## Demo

- **Live Demo**: [Themis VietLegal GraphRAG](https://generous-mindfulness-production-afc3.up.railway.app/)
- **API Documentation**: [Swagger UI](https://themis-vn-graphrag-production.up.railway.app/docs)

Start the stack locally and open [http://localhost:3005](http://localhost:3005). The demo flow is intentionally short:

1. Ask a Vietnamese legal question.
2. Choose a retrieval mode: vector, vector + Cypher, or adaptive.
3. Inspect the answer and open its evidence drawer.
4. Review benchmark and system-health signals.

The API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).

## Architecture

```text
User question
    |
    |- PII scrubber + query normalization
    |- intent/fact extraction
    |- vector retrieval ---------
    |- Neo4j graph retrieval -----|
    |- reranking + evidence grading
    |- grounded answer generation
    `- citation/hash validation -> answer or safe abstention
```

The backend exposes a synchronous FastAPI API. The frontend is a Next.js App Router application with three surfaces: public demo, Research Workbench and Admin & Graph Ops.

## Quickstart with Docker

### 1. Configure secrets

```bash
cp .env.example .env
```

Set the OpenAI and Neo4j values in `.env`. Never commit real credentials.

### 2. Build and run

```bash
docker compose up --build -d
```

Open:

- Frontend: http://localhost:3005
- API: http://localhost:8000
- Swagger: http://localhost:8000/docs
- Health: http://localhost:8000/api/health

Stop the stack with `docker compose down`.

## Local development

### Backend

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.server:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend runs on port `3005`. Its server-side API proxy uses `INTERNAL_API_URL`; Docker sets this to `http://backend:8000` automatically.

## API example

```bash
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Doanh nghiệp phải lưu giữ hồ sơ chất thải nguy hại trong bao lâu?",
    "retrieval_mode": "adaptive",
    "top_k": 5,
    "use_cache": true
  }'
```

Useful endpoints:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Neo4j and corpus health |
| `POST` | `/api/query` | Run the legal QA workflow |
| `GET` | `/api/evidence/{evidence_id}` | Inspect canonical evidence |
| `GET` | `/api/benchmark` | Read benchmark metrics |
| `GET` | `/api/memory/semantic/stats` | Read semantic-cache statistics |

## Project structure

```text
app/
|- core/          # LLM, embeddings and Neo4j clients
|- guardrails/    # PII scrubbing and safety checks
|- memory/        # short-, long-, episodic- and semantic memory
|- nodes/         # LangGraph workflow nodes
|- retrieval/     # vector, graph retrieval and reranking
|- schemas.py     # Pydantic request/response models
`- server.py      # FastAPI application
frontend/
`- src/           # Next.js demo, workbench and admin UI
data/              # curated legal corpus and registries
evaluation/        # golden cases and benchmark runners
tests/             # unit and regression tests
```

## Quality and evaluation

Run the test suite:

```bash
pytest
```

Retrieval on the 40 answerable golden questions ([raw results](evaluation/reports/retrieval_baseline_raw.json)):

| Metric | Vector (default) | Vector + graph (experimental) |
| --- | ---: | ---: |
| Hit@1 | 82.5% | 10.0% |
| Hit@5 | 95.0% | 85.0% |

Graph expansion currently hurts retrieval. The [rework design](docs/superpowers/specs/2026-12-26-themis-rework-design.md) explains how it will be rebuilt and when it may become the default again.

Measure answers, citations and abstention for both modes on the same questions (needs Neo4j and LLM credentials):

```bash
python -m evaluation.run_benchmark --modes vector vector_cypher
```

The report includes confidence intervals, failed calls and wrong refusals. Figures describe the included corpus, not every legal question.

## Security and responsible use

- Keep `.env`, API keys and database credentials out of Git.
- Treat answers as research assistance, not formal legal advice.
- Verify the cited primary source and its current validity before making a legal or business decision.
- Do not send real personal data to a local or development instance without appropriate controls.

## Roadmap

- Expand the curated Vietnamese legal corpus beyond environmental law.
- Add source freshness/version tracking and document-level change alerts.
- Improve multilingual query normalization and evaluation coverage.
- Add production observability, authentication and rate limiting.

## License

MIT. See [LICENSE](LICENSE).

## Author / portfolio

Public repository and live demo links:

- GitHub: [tuantruong1607/themis-vn-graphrag](https://github.com/tuantruong1607/themis-vn-graphrag)
- Live Demo: [Themis VietLegal GraphRAG](https://generous-mindfulness-production-afc3.up.railway.app/)
- CV: `Themis VietLegal GraphRAG` — [GitHub](https://github.com/tuantruong1607/themis-vn-graphrag)