"""Node: validate_citations — Strict verification of cited evidence IDs, anti-hallucination, and Layer 3 Trap Parameter Interceptor."""

from __future__ import annotations

import logging
import re
from typing import Any

from app.core.llm import LLMClient
from app.prompts import HALLUCINATION_GRADER_SYSTEM_PROMPT
from app.schemas import CitationItem
from app.state import GraphState
from app.utils.parsing import parse_bool
from app.utils.trace import record_node_error

logger = logging.getLogger("app.nodes.validate_citations")

CITATION_PATTERN = re.compile(r"sha256:[a-fA-F0-9]{64}")
NUMERIC_ASSERTION_PATTERN = re.compile(r"\b\d+[\d.,]*\s*(?:đồng|triệu|tỷ|nghìn|vnđ|vnd|usd|ngày|tháng)\b", re.IGNORECASE)


def validate_citations_node(
    state: GraphState,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    """Validate cited evidence IDs and intercept hallucinated trap parameters."""
    answer = state.get("answer", "")
    graded_items = state.get("graded_items", [])
    missing_target_param = bool(state.get("missing_target_parameter", False))

    if not answer or not graded_items:
        return {
            "citations": [],
            "grounded": False,
            "should_abstain": True,
        }

    # 1. Extract cited evidence IDs
    valid_ids_set = {item.evidence_id for item in graded_items}
    cited_ids = list(dict.fromkeys(CITATION_PATTERN.findall(answer)))

    logger.info("Validate node: answer cited %d IDs (valid set size: %d)", len(cited_ids), len(valid_ids_set))

    if not cited_ids:
        logger.warning("Validate node: answer cites no evidence -> triggering abstain")
        return {
            "citations": [],
            "grounded": False,
            "should_abstain": True,
        }

    # 2. Check citation validity against retrieved set
    invalid_ids = [cid for cid in cited_ids if cid not in valid_ids_set]
    if invalid_ids:
        logger.warning("Validate node: Invalid/fabricated evidence IDs detected: %s -> triggering abstain", invalid_ids)
        return {
            "citations": [],
            "grounded": False,
            "should_abstain": True,
        }

    # 3. Layer 3: Post-Validation Trap Parameter Interceptor
    if missing_target_param:
        evidence_text = " ".join([it.content for it in graded_items])
        has_number_in_evidence = bool(NUMERIC_ASSERTION_PATTERN.search(evidence_text))
        has_number_in_answer = bool(NUMERIC_ASSERTION_PATTERN.search(answer))

        if has_number_in_answer and not has_number_in_evidence:
            lowered_ans = answer.lower()
            explains_absence = any(
                phrase in lowered_ans
                for phrase in [
                    "không quy định",
                    "không nêu cụ thể",
                    "chưa quy định mức",
                    "giao chính phủ",
                    "văn bản dưới luật",
                    "hướng dẫn chi tiết",
                ]
            )
            if not explains_absence:
                logger.warning("Validate node: Intercepted ungrounded numerical assertion in trap parameter query -> triggering abstain")
                return {
                    "citations": [],
                    "grounded": False,
                    "should_abstain": True,
                }

    citations = [
        CitationItem(
            evidence_id=cid,
            quote="",
            source="NamSyntax/Vietnamese-Legal-QA-RAG",
        )
        for cid in cited_ids
    ]

    # 4. Hallucination check via LLM
    llm = llm_client or LLMClient()
    docs_summary = "\n".join([f"- {it.content}" for it in graded_items])
    prompt = f"Tài liệu:\n{docs_summary}\n\nCâu trả lời:\n{answer}\n\nĐánh giá JSON:"
    res = llm.extract_structured(prompt=prompt, system_prompt=HALLUCINATION_GRADER_SYSTEM_PROMPT)

    # Only an explicit confirmation passes: an unreadable verdict is not a check.
    grounded = parse_bool(res.get("grounded"))
    trace = state.get("trace", {})
    if grounded is None:
        record_node_error(trace, "validate_citations", "unreadable groundedness verdict")
    if grounded is not True:
        logger.warning("Validate node: groundedness not confirmed by grader -> triggering abstain")
        return {
            "citations": [],
            "grounded": False,
            "should_abstain": True,
            "trace": trace,
        }

    logger.info("Validate node: citations passed and groundedness confirmed.")
    return {
        "citations": citations,
        "grounded": True,
        "should_abstain": False,
    }
