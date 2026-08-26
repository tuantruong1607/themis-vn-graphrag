"""Vietnamese NLP utilities, regex patterns, and text normalization."""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

# Vietnamese legal reference pattern: Điều/Chương/Mục/Khoản + số La Mã hoặc số Ả Rập
_LEGAL_REF_PATTERN = re.compile(
    r"\b(điều|chương|mục|khoản)\s+([ivxlcdm]+|\d+)",
    re.IGNORECASE,
)

# Common Roman numerals map
_ROMAN_TO_INT = {
    "i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5,
    "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10,
    "xi": 11, "xii": 12, "xiii": 13, "xiv": 14, "xv": 15,
    "xvi": 16, "xvii": 17, "xviii": 18, "xix": 19, "xx": 20,
}

_INT_TO_ROMAN = {v: k.upper() for k, v in _ROMAN_TO_INT.items()}

# Curated Vietnamese stopwords for lightweight lexical scoring
VIETNAMESE_STOPWORDS = frozenset(
    {
        "là", "và", "của", "có", "được", "trong", "cho", "với", "các",
        "này", "đó", "những", "để", "khi", "từ", "theo", "về", "như",
        "thì", "mà", "nhưng", "hoặc", "nếu", "vì", "do", "bởi", "tại",
        "đã", "đang", "sẽ", "còn", "cũng", "rất", "lại", "nên", "phải",
        "bạn", "tôi", "chúng", "họ", "nó", "gì", "nào", "sao", "bao",
    }
)

_PUNCT_RE = re.compile(r"[^\w\s]")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_vietnamese_text(text: str) -> str:
    """Normalize text using Unicode NFC, trim and collapse multiple whitespaces."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFC", text)
    cleaned = _WHITESPACE_RE.sub(" ", normalized).strip()
    return cleaned


def tokenize_vietnamese(text: str) -> set[str]:
    """Tokenize Vietnamese text, returning lowercase content words without stopwords."""
    normalized = normalize_vietnamese_text(text).lower()
    cleaned = _PUNCT_RE.sub(" ", normalized)
    return {w for w in cleaned.split() if len(w) > 1 and w not in VIETNAMESE_STOPWORDS}


def fix_unicode_escapes(llm_output: Any) -> str:
    """Convert ``\\uXXXX`` escapes in JSON output to real UTF-8 Vietnamese characters."""
    text = llm_output.content if hasattr(llm_output, "content") else str(llm_output)
    try:
        match = re.search(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL) or re.search(
            r"(\{.*?\})", text, re.DOTALL
        )
        if not match:
            return text
        json_text = match.group(1)
        fixed = re.sub(
            r"\\u([0-9a-fA-F]{4})",
            lambda m: chr(int(m.group(1), 16)),
            json_text,
        )
        try:
            json.loads(fixed)
            return text.replace(json_text, fixed)
        except json.JSONDecodeError:
            return text
    except Exception:
        return text
