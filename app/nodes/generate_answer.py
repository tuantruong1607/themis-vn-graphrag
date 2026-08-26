"""Node: generate_answer — Grounded legal answer generation with Layer 3 missing parameter instructions."""

from __future__ import annotations

import logging
from typing import Any

from app.core.llm import LLMClient
from app.memory.case_fact_sheet import CaseFactSheet
from app.prompts import LEGAL_GENERATOR_SYSTEM_PROMPT
from app.state import GraphState

logger = logging.getLogger("app.nodes.generate_answer")


def format_evidence_context(graded_items: list[Any]) -> str:
    """Format graded evidence chunks and their graph relations for the prompt."""
    blocks: list[str] = []
    for idx, item in enumerate(graded_items, start=1):
        block = f"--- BẰNG CHỨNG {idx} (ID: {item.evidence_id}) ---\n"
        block += f"Nội dung: {item.content}\n"
        if item.entities:
            block += f"Thực thể liên quan: {', '.join(item.entities[:8])}\n"
        if item.relationships:
            block += f"Mối quan hệ pháp lý: {'; '.join(item.relationships[:5])}\n"
        blocks.append(block)
    return "\n".join(blocks)


def generate_answer_node(
    state: GraphState,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    """Generate a legally grounded answer citing retrieved evidence IDs with active case facts and trap parameter handling."""
    query = state.get("normalized_question", state.get("question", ""))
    graded_items = state.get("graded_items", [])
    raw_sheet = state.get("case_fact_sheet", {})
    fact_sheet = CaseFactSheet(**raw_sheet) if isinstance(raw_sheet, dict) else raw_sheet
    missing_target_param = bool(state.get("missing_target_parameter", False))
    target_param_type = state.get("target_param_type", "thông số cụ thể")

    if not graded_items:
        return {"answer": "", "should_abstain": True}

    llm = llm_client or LLMClient()
    context_str = format_evidence_context(graded_items)

    case_context = fact_sheet.to_context_string()
    case_section = f"\n\n{case_context}\n" if case_context else ""

    missing_param_instruction = ""
    if missing_param_instruction or missing_target_param:
        missing_param_instruction = (
            f"\n\n[CHỈ DẪN BẮT BUỘC VỀ BẪY THÔNG SỐ]:\n"
            f"Người dùng đang hỏi về con số/thông số định lượng cụ thể ({target_param_type}), "
            f"tuy nhiên tài liệu văn bản luật hiện tại KHÔNG quy định con số/mức tiền/số ngày cụ thể. "
            f"BẠN PHẢI NÊU RÕ: Điều luật có quy định về nghĩa vụ/thủ tục liên quan (kèm trích dẫn mã evidence_id), "
            f"nhưng KHÔNG quy định con số cụ thể bằng tiền/ngày mà giao Chính phủ/Bộ chủ quản hướng dẫn chi tiết tại văn bản dưới luật. "
            f"TUYỆT ĐỐI KHÔNG TỰ BỊA ĐẶT CON SỐ."
        )

    user_prompt = (
        f"BẰNG CHỨNG PHÁP LÝ:\n{context_str}"
        f"{case_section}"
        f"{missing_param_instruction}"
        f"\n\nCÂU HỎI NGƯỜI DÙNG:\n{query}"
        f"\n\nTRẢ LỜI CĂN CỨ VÀ TRÍCH DẪN [evidence_id: sha256:...]:"
    )

    raw_answer = llm.generate(
        prompt=user_prompt,
        system_prompt=LEGAL_GENERATOR_SYSTEM_PROMPT,
        temperature=0.0,
    )

    logger.info("Generate node: generated answer (%d chars, MissingParam=%s)", len(raw_answer), missing_target_param)

    return {
        "answer": raw_answer,
    }
