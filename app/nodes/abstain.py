"""Node: abstain — Safe refusal response when evidence is weak or citation fails."""

from __future__ import annotations

import logging
from typing import Any

from app.state import GraphState

logger = logging.getLogger("app.nodes.abstain")


def abstain_node(state: GraphState) -> dict[str, Any]:
    """Emit a polite, actionable legal refusal and empty citations."""
    logger.info("Abstain node reached: formatting safe refusal message.")
    question = state.get("question", "")
    missing_parameter = bool(state.get("missing_target_parameter", False))
    if missing_parameter:
        next_step = (
            "Câu hỏi đang yêu cầu một con số/thời hạn cụ thể nhưng các đoạn được truy xuất "
            "không chứa thông số đó. Hãy nêu rõ tên thủ tục, đối tượng áp dụng hoặc văn bản "
            "hướng dẫn dưới luật cần tra cứu."
        )
    else:
        next_step = (
            "Hãy thử nêu rõ loại thủ tục, đối tượng áp dụng, cơ quan có thẩm quyền hoặc số "
            "điều/khoản (nếu biết). Với dự án đầu tư, nên bổ sung nhóm dự án, ngành, công "
            "suất và địa bàn."
        )

    answer = (
        "Xin lỗi, **tài liệu hiện có trong cơ sở dữ liệu không chứa đủ căn cứ pháp lý** "
        f"để trả lời chính xác câu hỏi: “{question}”.\n\n"
        f"**Thông tin cần bổ sung:** {next_step}\n\n"
        "Bạn cũng có thể đối chiếu tại Cơ sở dữ liệu quốc gia về văn bản pháp luật hoặc "
        "tham vấn luật sư có chuyên môn.\n\n"
        "*Lưu ý: Đây là hệ thống nghiên cứu thử nghiệm (Research Prototype), không thay "
        "thế tư vấn pháp lý chuyên nghiệp.*"
    )
    return {
        "answer": answer,
        "citations": [],
        "grounded": False,
        "should_abstain": True,
    }
