"""Live demonstration script running real questions through the compiled LangGraph workflow."""

from __future__ import annotations

import json
import logging
from app.workflow import run_workflow

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("demo_query")


def test_live_questions() -> None:
    questions = [
        ("1. Factoid Query", "Theo Luật Bảo vệ môi trường, Giấy phép môi trường được định nghĩa như thế nào?"),
        ("2. Multi-hop Query", "Sự khác biệt cơ bản về tính chất áp dụng giữa quy chuẩn kỹ thuật môi trường và tiêu chuẩn môi trường là gì?"),
        ("3. Unanswerable Query (Safe Abstain)", "Mức phạt đối với tổ chức không có Giấy phép môi trường khi nhập khẩu phế liệu từ nước ngoài là bao nhiêu triệu đồng?"),
    ]

    for title, q in questions:
        logger.info("\n" + "="*70)
        logger.info("TEST: %s", title)
        logger.info("QUESTION: %s", q)
        logger.info("="*70)

        res = run_workflow(question=q, retrieval_mode="vector_cypher", top_k=5)

        logger.info("RESPONSE:")
        logger.info("Answer:\n%s", res.answer)
        logger.info("Citations: %s", json.dumps([c.model_dump() for c in res.citations], ensure_ascii=False, indent=2))
        logger.info("Abstained: %s", res.abstained)
        logger.info("Retrieval Metadata: %s", json.dumps(res.retrieval, ensure_ascii=False))


if __name__ == "__main__":
    test_live_questions()
