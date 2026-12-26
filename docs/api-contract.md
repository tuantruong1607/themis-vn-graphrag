# API and Response Contract

The Chainlit interface is the initial public surface. This document defines a stable service contract so a REST API can be added without changing workflow semantics.

## Query request

```json
{
  "question": "Điều kiện để … là gì?",
  "retrieval_mode": "vector_cypher",
  "top_k": 5
}
```

| Field | Type | Rules |
|---|---|---|
| `question` | string | Required; trimmed UTF-8 text of 1–2,000 characters. |
| `retrieval_mode` | string | Optional; `vector`, `vector_cypher`, or `adaptive`. Default is `vector`. `adaptive` currently uses `vector`, because graph expansion scores lower on the golden set. |
| `top_k` | integer | Optional; inclusive range 1–10; default 5. |

## Successful answer or abstention

```json
{
  "answer": "…",
  "citations": [
    {
      "evidence_id": "sha256:…",
      "quote": "…",
      "source": "NamSyntax/Vietnamese-Legal-QA-RAG"
    }
  ],
  "retrieval": {
    "method": "vector_cypher",
    "top_k": 5,
    "latency_ms": 842,
    "graph_hops": 1
  },
  "abstained": false,
  "request_id": "uuid"
}
```

When `abstained` is `true`, `citations` is an empty list and `answer` clearly states that the corpus did not provide sufficient grounds. A normal abstention is a successful, safe result—not a server error.

## Errors

| Status / category | Meaning | Public response |
|---|---|---|
| `400 invalid_request` | Empty, oversized, or invalid request settings | Safe validation message and `request_id` |
| `429 rate_limited` | Deployment request limit exceeded | Retry guidance and `request_id` |
| `503 dependency_unavailable` | Neo4j or model provider unavailable/timeout | No generated legal claim; safe retry message and `request_id` |
| `500 internal_error` | Unexpected failure | Generic message and `request_id`; implementation details stay in logs |

## Compatibility rules

- Additive fields are allowed; existing field names and meanings remain stable within a major version.
- `evidence_id` is immutable once emitted.
- `latency_ms` is an integer measured server-side.
- The public response never contains API keys, internal Cypher, stack traces, or model chain-of-thought.
