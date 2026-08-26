"""Node: normalize_query — Context-aware query rewriting and text normalization."""

from __future__ import annotations

import logging
from typing import Any

from app.core.llm import LLMClient
from app.guardrails.pii_scrubber import get_pii_scrubber
from app.prompts import QUERY_REWRITER_SYSTEM_PROMPT
from app.state import GraphState
from app.utils.vietnamese import normalize_vietnamese_text

logger = logging.getLogger("app.nodes.normalize_query")

PRONOUN_MARKERS = ("điều này", "điều đó", "điều ấy", "vừa rồi", "ở trên", "luật đó", "nó", "quy định đó")


def normalize_query_node(state: GraphState, llm_client: LLMClient | None = None) -> dict[str, Any]:
    """Normalize input query, scrub PII (PDPL 2025), and resolve conversational pronouns using chat history."""
    raw_question = state.get("question", "")
    chat_history = state.get("chat_history", "").strip()

    # Step 1: Input Layer PII Sanitization (Presidio + Vietnam Regex)
    scrubber = get_pii_scrubber()
    scrubbed_result = scrubber.scrub(raw_question)
    cleaned = normalize_vietnamese_text(scrubbed_result["sanitized_text"])

    if chat_history:
        scrubbed_history = scrubber.scrub(chat_history)["sanitized_text"]
    else:
        scrubbed_history = ""

    # Step 2: Check if rewriting with context is necessary
    has_pronouns = any(p in cleaned.lower() for p in PRONOUN_MARKERS)
    if scrubbed_history and has_pronouns:
        llm = llm_client or LLMClient()
        prompt = f"Lịch sử hội thoại:\n{scrubbed_history}\n\nCâu hỏi người dùng:\n{cleaned}\n\nCâu hỏi viết lại:"
        rewritten = llm.generate(prompt=prompt, system_prompt=QUERY_REWRITER_SYSTEM_PROMPT).strip()
        if rewritten:
            logger.info("Rewrote query: '%s' -> '%s'", cleaned, rewritten)
            cleaned = normalize_vietnamese_text(rewritten)

    return {
        "normalized_question": cleaned,
        "has_pii": scrubbed_result["has_pii"],
        "detected_pii": scrubbed_result["detected_pii"],
    }
