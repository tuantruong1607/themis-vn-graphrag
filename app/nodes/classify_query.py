"""Node: classify_query — Classify intent and detect quantitative trap parameters."""

from __future__ import annotations

import logging
import re
from typing import Any

from app.core.llm import LLMClient
from app.prompts import QUERY_CLASSIFIER_SYSTEM_PROMPT
from app.state import GraphState
from app.utils.trace import record_node_error

logger = logging.getLogger("app.nodes.classify_query")

COUNTING_KEYWORDS = (
    "bao nhiêu điều", "có mấy điều", "tổng số điều", "tổng cộng mấy",
    "số lượng điều", "đếm", "mấy điều", "how many",
)

CURRENCY_TRAP_PATTERNS = [
    r"mức phí cụ thể",
    r"bao nhiêu tiền",
    r"phí bao nhiêu",
    r"biểu phí",
    r"lệ phí cụ thể",
    r"chi phí bao nhiêu",
]

DURATION_TRAP_PATTERNS = [
    r"thời hạn cụ thể bao nhiêu ngày",
    r"trong vòng bao nhiêu ngày làm việc",
    r"thời hạn bao nhiêu ngày",
    r"bao nhiêu ngày làm việc",
    r"thời gian cụ thể là bao lâu",
]

FINE_TRAP_PATTERNS = [
    r"mức phạt cụ thể là bao nhiêu",
    r"bị phạt bao nhiêu tiền",
    r"phạt tiền từ bao nhiêu",
]


def detect_trap_parameters(query: str) -> tuple[bool, str | None]:
    """Layer 1: Detect if user is asking for strict numerical parameters."""
    lowered = query.lower()
    if any(re.search(p, lowered) for p in CURRENCY_TRAP_PATTERNS):
        return True, "currency"
    if any(re.search(p, lowered) for p in DURATION_TRAP_PATTERNS):
        return True, "duration_days"
    if any(re.search(p, lowered) for p in FINE_TRAP_PATTERNS):
        return True, "fine"
    return False, None


def classify_query_node(state: GraphState, llm_client: LLMClient | None = None) -> dict[str, Any]:
    """Classify the normalized query to select optimal retrieval path and detect trap parameters."""
    query = state.get("normalized_question", state.get("question", ""))
    lowered = query.lower()

    requires_exact_number, target_param_type = detect_trap_parameters(query)

    # Heuristic fast-path for counting / quantitative questions across law structure
    if any(k in lowered for k in COUNTING_KEYWORDS):
        logger.info("Classified as structured_counting via keyword heuristic.")
        return {
            "query_type": "structured_counting",
            "requires_exact_number": False,
            "target_param_type": None,
        }

    llm = llm_client or LLMClient()
    prompt = f"Câu hỏi: {query}\n\nPhân loại JSON:"
    res = llm.extract_structured(prompt=prompt, system_prompt=QUERY_CLASSIFIER_SYSTEM_PROMPT)

    trace = state.get("trace", {})
    if "query_type" not in res:
        record_node_error(trace, "classify_query", "no query type returned")
    q_type = str(res.get("query_type", "factoid")).strip().lower()
    if q_type not in {"factoid", "multi_hop", "structured_counting", "unknown"}:
        q_type = "factoid"

    logger.info("Classified query '%s' as '%s' (TrapParam: %s)", query[:40], q_type, target_param_type)
    return {
        "query_type": q_type,
        "requires_exact_number": requires_exact_number,
        "target_param_type": target_param_type,
        "trace": trace,
    }
