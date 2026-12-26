"""Node: retrieve — Dispatch to configured or routed retriever."""

from __future__ import annotations

import logging
from typing import Any

from app.config import get_settings
from app.retrieval.base import BaseRetriever
from app.retrieval.vector_cypher_retriever import VectorCypherRetriever
from app.retrieval.vector_retriever import VectorRetriever
from app.state import GraphState

logger = logging.getLogger("app.nodes.retrieve")


def retrieve_node(
    state: GraphState,
    retriever: BaseRetriever | None = None,
) -> dict[str, Any]:
    """Execute retrieval against Neo4j using the requested or default retriever."""
    query = state.get("normalized_question", state.get("question", ""))
    mode = state.get("retrieval_mode", "vector_cypher")
    top_k = state.get("top_k", 5)
    query_type = state.get("query_type", "factoid")

    if retriever is None:
        settings = get_settings()
        # Graph expansion lowers Hit@k on the golden set, so "adaptive" stays on vector.
        if mode in ("vector", "adaptive"):
            retriever_instance = VectorRetriever(settings=settings)
        else:
            retriever_instance = VectorCypherRetriever(settings=settings)
    else:
        retriever_instance = retriever

    # Forward query_type if supported by VectorCypherRetriever
    if isinstance(retriever_instance, VectorCypherRetriever):
        res = retriever_instance.retrieve(query=query, top_k=top_k, query_type=query_type)
    else:
        res = retriever_instance.retrieve(query=query, top_k=top_k)

    trace = state.get("trace", {})
    trace["retrieval_latency_ms"] = res.metadata.latency_ms
    trace["retrieval_method"] = res.metadata.method
    trace["retrieved_count"] = len(res.items)

    logger.info("Retrieve node: fetched %d items with '%s' (%dms)", len(res.items), res.metadata.method, res.metadata.latency_ms)

    return {
        "retrieved_items": res.items,
        "trace": trace,
    }
