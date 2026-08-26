"""Unit tests for Vietnamese NLP utilities and text normalization."""

from __future__ import annotations

from app.utils.vietnamese import (
    VIETNAMESE_STOPWORDS,
    _LEGAL_REF_PATTERN,
    fix_unicode_escapes,
    normalize_vietnamese_text,
    tokenize_vietnamese,
)


def test_normalize_vietnamese_text() -> None:
    raw = "  Điều   7.   Quản  lý   chất thải\nnguy hại   "
    expected = "Điều 7. Quản lý chất thải nguy hại"
    assert normalize_vietnamese_text(raw) == expected


def test_legal_ref_pattern_matching() -> None:
    text1 = "Theo quy định tại Điều 15 và Khoản 2 của Chương III"
    matches = _LEGAL_REF_PATTERN.findall(text1)
    # Expected matches: [('Điều', '15'), ('Khoản', '2'), ('Chương', 'III')]
    assert len(matches) == 3
    assert matches[0] == ("Điều", "15")
    assert matches[1] == ("Khoản", "2")
    assert matches[2] == ("Chương", "III")


def test_tokenize_vietnamese_removes_stopwords() -> None:
    text = "Bảo vệ môi trường là quyền và nghĩa vụ của mọi cá nhân"
    tokens = tokenize_vietnamese(text)
    assert "bảo" in tokens
    assert "vệ" in tokens
    assert "môi" in tokens
    assert "trường" in tokens
    # Stopwords like 'là', 'và', 'của' must be filtered out
    assert "là" not in tokens
    assert "và" not in tokens
    assert "của" not in tokens


def test_fix_unicode_escapes() -> None:
    raw_json = '{"answer": "\\u0110i\\u1ec1u 5 quy \\u0111\\u1ecbnh v\\u1ec1 b\\u1ea3o v\\u1ec7 m\\u00f4i tr\\u01b0\\u1eddng"}'
    fixed = fix_unicode_escapes(raw_json)
    assert "Điều 5 quy định về bảo vệ môi trường" in fixed
