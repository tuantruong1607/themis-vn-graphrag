"""Unit tests for Input Layer PII Scrubber Guardrail (Vietnam PDPL 2025)."""

from __future__ import annotations

from app.guardrails.pii_scrubber import PIIScrubber
from app.nodes.normalize_query import normalize_query_node
from app.state import GraphState


def test_pii_scrubber_vietnam_regex():
    scrubber = PIIScrubber(enable_presidio=False)

    # 1. Test CCCD (12 digits)
    text_cccd = "Tôi có số CCCD 034098123456 cần hỏi về giấy phép môi trường."
    res_cccd = scrubber.scrub(text_cccd)
    assert "[CCCD]" in res_cccd["sanitized_text"]
    assert "034098123456" not in res_cccd["sanitized_text"]
    assert res_cccd["has_pii"] is True
    assert any(p["type"] == "CCCD" for p in res_cccd["detected_pii"])

    # 2. Test Phone VN (+84 / 09...)
    text_phone = "Liên hệ qua số 0912345678 hoặc +84987654321 để tư vấn."
    res_phone = scrubber.scrub(text_phone)
    assert "[PHONE_VN]" in res_phone["sanitized_text"]
    assert "0912345678" not in res_phone["sanitized_text"]
    assert "+84987654321" not in res_phone["sanitized_text"]
    assert res_phone["has_pii"] is True

    # 3. Test Tax Code (10 or 13 digits)
    text_tax = "Mã số thuế của công ty tôi là 0101234567 hoặc 0101234567-001."
    res_tax = scrubber.scrub(text_tax)
    assert "[TAX_CODE]" in res_tax["sanitized_text"]
    assert "0101234567" not in res_tax["sanitized_text"]
    assert "0101234567-001" not in res_tax["sanitized_text"]
    assert res_tax["has_pii"] is True

    # 4. Test Email & Bank Card
    text_misc = "Gửi về email giangvien@vinuni.edu.vn và số thẻ 9704 1234 5678 9012."
    res_misc = scrubber.scrub(text_misc)
    assert "[EMAIL]" in res_misc["sanitized_text"]
    assert "[BANK_CARD]" in res_misc["sanitized_text"]
    assert "giangvien@vinuni.edu.vn" not in res_misc["sanitized_text"]
    assert res_misc["has_pii"] is True


def test_pii_scrubber_clean_query():
    scrubber = PIIScrubber(enable_presidio=False)
    text_clean = "Quy định về đánh giá tác động môi trường sơ bộ gồm những gì?"
    res_clean = scrubber.scrub(text_clean)
    assert res_clean["has_pii"] is False
    assert len(res_clean["detected_pii"]) == 0
    assert res_clean["sanitized_text"] == text_clean


def test_normalize_query_node_with_pii():
    state: GraphState = {
        "question": "Tôi là chủ doanh nghiệp có MST 0312345678 và CCCD 079123456789, hỏi thủ tục cấp phép?",
        "chat_history": "",
    }
    result = normalize_query_node(state)
    assert result["has_pii"] is True
    assert "[TAX_CODE]" in result["normalized_question"]
    assert "[CCCD]" in result["normalized_question"]
    assert "0312345678" not in result["normalized_question"]
    assert "079123456789" not in result["normalized_question"]
