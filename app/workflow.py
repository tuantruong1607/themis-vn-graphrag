"""LangGraph StateGraph workflow assembly with 4-tier memory management for VietLegal GraphRAG."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph

from app.memory.manager import get_memory_manager
from app.nodes.abstain import abstain_node
from app.nodes.classify_query import classify_query_node
from app.nodes.extract_case_facts import extract_case_facts_node
from app.nodes.finalize import finalize_node
from app.nodes.generate_answer import generate_answer_node
from app.nodes.grade_evidence import grade_evidence_node
from app.nodes.normalize_query import normalize_query_node
from app.nodes.retrieve import retrieve_node
from app.nodes.validate_citations import validate_citations_node
from app.schemas import QueryResponse
from app.state import GraphState

logger = logging.getLogger("app.workflow")

# Bump whenever answers may change: cached answers from other versions are not served.
PIPELINE_VERSION = "2"


# Conditional routing functions
def route_after_grading(state: GraphState) -> Literal["generate_answer", "abstain"]:
    """Decide whether to proceed to answer generation or abstain due to insufficient evidence."""
    if state.get("should_abstain", False) or not state.get("graded_items"):
        logger.info("Routing after grading: -> abstain (evidence insufficient)")
        return "abstain"
    logger.info("Routing after grading: -> generate_answer (evidence sufficient)")
    return "generate_answer"


def route_after_validation(state: GraphState) -> Literal["finalize", "abstain"]:
    """Decide whether citations are valid or if hallucination triggered abstention."""
    if state.get("should_abstain", False):
        logger.info("Routing after validation: -> abstain (citation invalid or hallucinated)")
        return "abstain"
    logger.info("Routing after validation: -> finalize (valid citations)")
    return "finalize"


def build_graph() -> Any:
    """Construct and compile the LangGraph workflow with full 4-tier memory integration."""
    workflow = StateGraph(GraphState)

    # 1. Add all nodes
    workflow.add_node("normalize_query", normalize_query_node)
    workflow.add_node("extract_case_facts", extract_case_facts_node)
    workflow.add_node("classify_query", classify_query_node)
    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("grade_evidence", grade_evidence_node)
    workflow.add_node("generate_answer", generate_answer_node)
    workflow.add_node("validate_citations", validate_citations_node)
    workflow.add_node("abstain", abstain_node)
    workflow.add_node("finalize", finalize_node)

    # 2. Add fixed edges
    workflow.add_edge(START, "normalize_query")
    workflow.add_edge("normalize_query", "extract_case_facts")
    workflow.add_edge("extract_case_facts", "classify_query")
    workflow.add_edge("classify_query", "retrieve")
    workflow.add_edge("retrieve", "grade_evidence")

    # 3. Add conditional branching
    workflow.add_conditional_edges(
        "grade_evidence",
        route_after_grading,
        {
            "generate_answer": "generate_answer",
            "abstain": "abstain",
        },
    )

    workflow.add_edge("generate_answer", "validate_citations")

    workflow.add_conditional_edges(
        "validate_citations",
        route_after_validation,
        {
            "finalize": "finalize",
            "abstain": "abstain",
        },
    )

    workflow.add_edge("abstain", "finalize")
    workflow.add_edge("finalize", END)

    app = workflow.compile()
    logger.info("LangGraph workflow compiled successfully with 4-tier memory.")
    return app


# Singleton compiled workflow instance
_COMPILED_APP = None


def get_workflow_app() -> Any:
    global _COMPILED_APP
    if _COMPILED_APP is None:
        _COMPILED_APP = build_graph()
    return _COMPILED_APP


def execute_pipeline(
    question: str,
    retrieval_mode: str = "vector",
    top_k: int = 5,
    chat_history: str = "",
    session_id: str = "",
    case_facts: dict[str, Any] | None = None,
) -> GraphState:
    """Run the graph once without reading or writing any memory tier."""
    start_time = time.perf_counter()
    initial_state: GraphState = {
        "session_id": session_id,
        "question": question,
        "chat_history": chat_history,
        "normalized_question": question,
        "query_type": "factoid",
        "retrieval_mode": retrieval_mode,
        "top_k": top_k,
        "case_fact_sheet": case_facts or {},
        "retrieved_items": [],
        "graded_items": [],
        "citations": [],
        "answer": "",
        "grounded": False,
        "should_abstain": False,
        "retry_count": 0,
        "trace": {
            "request_id": str(uuid.uuid4()),
        },
    }
    final_state = get_workflow_app().invoke(initial_state)
    final_state["trace"]["total_latency_ms"] = int((time.perf_counter() - start_time) * 1000)
    return final_state


def run_workflow(
    question: str,
    session_id: str = "",
    user_id: str = "default_user",
    chat_history: str = "",
    retrieval_mode: str = "vector",
    top_k: int = 5,
    use_cache: bool = True,
) -> QueryResponse:
    """Execute the legal QA workflow with Short-Term, Long-Term, Episodic, and Semantic memory."""
    mem = get_memory_manager()

    # Load context from Short-Term, Long-Term, and Episodic memory
    mem_ctx = mem.get_context_for_query(session_id=session_id, user_id=user_id)
    resolved_history = chat_history or mem_ctx.get("chat_history", "")
    active_facts = mem_ctx.get("case_facts", {})

    # The cache is shared by all users, so answers that depend on a conversation stay out.
    shareable = not resolved_history and not active_facts
    cache_key = f"{PIPELINE_VERSION}:{retrieval_mode}:{top_k}" if shareable else None

    # 1. Semantic Memory: Check Verified QA Cache
    if use_cache and cache_key:
        cached_resp = mem.semantic.lookup(question, cache_key)
        if cached_resp:
            if session_id:
                mem.short_term.add_turn(session_id, "user", question)
                mem.short_term.add_turn(
                    session_id,
                    "themis",
                    cached_resp.answer,
                    citations=[c.model_dump() for c in cached_resp.citations],
                    retrieval=cached_resp.retrieval,
                )
            return cached_resp

    final_state = execute_pipeline(
        question=question,
        retrieval_mode=retrieval_mode,
        top_k=top_k,
        chat_history=resolved_history,
        session_id=session_id,
        case_facts=active_facts,
    )
    trace = final_state["trace"]

    citations = final_state.get("citations", [])
    retrieval_info = {
        "method": final_state.get("retrieval_mode", retrieval_mode),
        "top_k": top_k,
        "latency_ms": trace.get("retrieval_latency_ms", 0),
        "graph_hops": 1 if "cypher" in retrieval_mode else 0,
        "total_latency_ms": trace["total_latency_ms"],
        "case_facts": final_state.get("case_fact_sheet", {}),
    }

    response = QueryResponse(
        answer=final_state.get("answer", ""),
        citations=citations,
        retrieval=retrieval_info,
        abstained=final_state.get("should_abstain", False),
        request_id=trace["request_id"],
    )

    # 2. Record turn across Short-Term, Episodic, and Semantic memory tiers
    mem.record_turn(
        session_id=session_id,
        question=question,
        answer=response.answer,
        citations=citations,
        retrieval=retrieval_info,
        cache_key=cache_key,
        case_facts=final_state.get("case_fact_sheet"),
        abstained=response.abstained,
    )

    return response
