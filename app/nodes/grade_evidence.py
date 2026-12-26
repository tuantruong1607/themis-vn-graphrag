"""Node: grade_evidence — Two-Tier Granular-Holistic document relevance grading and Layer 2 deterministic fact-check."""

from __future__ import annotations

import logging
import re
from typing import Any

from app.core.llm import LLMClient
from app.prompts import DOC_GRADER_SYSTEM_PROMPT
from app.schemas import EvidenceItem
from app.state import GraphState
from app.utils.parsing import parse_bool
from app.utils.trace import record_node_error

logger = logging.getLogger("app.nodes.grade_evidence")

CURRENCY_REGEX = re.compile(r"\b\d+[\d.,]*\s*(?:đồng|triệu|tỷ|nghìn|vnđ|vnd|usd)\b", re.IGNORECASE)
DURATION_REGEX = re.compile(r"\b\d+\s*(?:ngày|tháng|năm|giờ)\s*(?:làm việc)?\b", re.IGNORECASE)
FINE_REGEX = re.compile(r"\b(?:phạt tiền từ|phạt tiền)?\s*\d+[\d.,]*\s*(?:triệu|tỷ|đồng)\b", re.IGNORECASE)


def scan_for_numeric_entities(evidence_texts: list[str], param_type: str | None) -> bool:
    """Layer 2: Deterministically verify if target numerical entity exists in evidence."""
    if not param_type or not evidence_texts:
        return False

    combined = " ".join(evidence_texts)
    if param_type in ("currency", "fine"):
        return bool(CURRENCY_REGEX.search(combined) or FINE_REGEX.search(combined))
    if param_type == "duration_days":
        return bool(DURATION_REGEX.search(combined))
    return False


def _score_or(value: Any, default: float) -> float:
    """Return an LLM score as a float, or the default when it is not a number."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def grade_evidence_node(
    state: GraphState,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    """Two-Tier Granular-Holistic Grading: evaluates each chunk's relevance with global query context and fact-checks trap parameters."""
    query = state.get("normalized_question", state.get("question", ""))
    retrieved = state.get("retrieved_items", [])
    query_type = state.get("query_type", "factoid")
    requires_exact_number = bool(state.get("requires_exact_number", False))
    target_param_type = state.get("target_param_type")

    if not retrieved:
        logger.warning("Grade node: 0 items retrieved -> triggering abstain")
        return {
            "graded_items": [],
            "should_abstain": True,
            "missing_target_parameter": requires_exact_number,
        }

    # Layer 2: Deterministic Evidence Fact-Check for Trap Parameters
    evidence_texts = [item.content for item in retrieved]
    has_exact_number = scan_for_numeric_entities(evidence_texts, target_param_type) if requires_exact_number else True
    missing_target_parameter = requires_exact_number and not has_exact_number

    if missing_target_parameter:
        logger.info(
            "Layer 2 Fact-Check: Query demands '%s' but evidence lacks exact numerical entities -> MissingTargetParam=True",
            target_param_type,
        )

    llm = llm_client or LLMClient()
    graded_items: list[EvidenceItem] = []

    # Format all candidates into a structured list for itemized evaluation
    doc_blocks: list[str] = []
    for idx, item in enumerate(retrieved, start=1):
        doc_blocks.append(
            f"[{idx}] EVIDENCE_ID: {item.evidence_id} (Score: {item.score:.3f})\n"
            f"Nội dung:\n{item.content}\n"
        )
    combined_docs_str = "\n".join(doc_blocks)

    prompt = (
        f"CÂU HỎI NGƯỜI DÙNG: {query}\n"
        f"LOẠI CÂU HỎI: {query_type}\n\n"
        f"DANH SÁCH BẰNG CHỨNG ỨNG VIÊN CẦN CHẤM ĐIỂM:\n{combined_docs_str}\n\n"
        f"Hãy trả về JSON chấm điểm từng evidence_id theo định dạng đã yêu cầu:"
    )

    trace = state.get("trace", {})
    try:
        res = llm.extract_structured(prompt=prompt, system_prompt=DOC_GRADER_SYSTEM_PROMPT)
    except Exception as exc:
        logger.warning("Evidence grader failed: %s", exc)
        record_node_error(trace, "grade_evidence", f"{type(exc).__name__}: {exc}")
        res = {}

    raw_evaluations = res.get("evaluations")
    evaluations = raw_evaluations if isinstance(raw_evaluations, list) else []
    eval_map = {e.get("evidence_id", ""): e for e in evaluations if isinstance(e, dict)}
    is_sufficient = parse_bool(res.get("is_sufficient"))

    if eval_map:
        for item in retrieved:
            eval_data = eval_map.get(item.evidence_id)
            if eval_data:
                should_keep = parse_bool(eval_data.get("keep")) is True
                llm_score = _score_or(eval_data.get("score"), item.score)
                if should_keep and llm_score >= 0.50:
                    item.score = round(max(item.score, llm_score), 3)
                    graded_items.append(item)
                else:
                    logger.info("Filtered out irrelevant evidence %s (role: %s)", item.evidence_id[:16], eval_data.get("role", "noise"))
            else:
                # Fallback if specific ID was omitted by LLM output
                if item.score >= 0.76:
                    graded_items.append(item)
    elif not trace.get("node_errors"):
        record_node_error(trace, "grade_evidence", "no usable evaluations")

    # Similarity cannot tell answerable questions from traps, so without a grader
    # verdict nothing passes. Relevant evidence must also answer the question.
    should_abstain = not graded_items or is_sufficient is False

    trace["graded_count"] = len(graded_items)
    trace["filtered_count"] = len(retrieved) - len(graded_items)
    trace["is_sufficient"] = is_sufficient
    trace["missing_target_parameter"] = missing_target_parameter

    logger.info(
        "Two-Tier Grade node: %d/%d items relevant -> should_abstain=%s (missing_target_param=%s)",
        len(graded_items),
        len(retrieved),
        should_abstain,
        missing_target_parameter,
    )

    return {
        "graded_items": graded_items,
        "should_abstain": should_abstain,
        "missing_target_parameter": missing_target_parameter,
        "trace": trace,
    }
