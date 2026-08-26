"""Node: extract_case_facts — Extracts and retains structured case fact sheet parameters."""

from __future__ import annotations

import logging
import re
from typing import Any

from app.memory.case_fact_sheet import CaseFactSheet
from app.state import GraphState

logger = logging.getLogger("app.nodes.extract_case_facts")

# Keyword patterns for rule-based instant parameter recognition
GROUP_PATTERNS = {
    "Nhóm I": [r"nhóm\s*1\b", r"nhóm\s*i\b", r"nhóm\s*một\b"],
    "Nhóm II": [r"nhóm\s*2\b", r"nhóm\s*ii\b", r"nhóm\s*hai\b"],
    "Nhóm III": [r"nhóm\s*3\b", r"nhóm\s*iii\b", r"nhóm\s*ba\b"],
    "Nhóm IV": [r"nhóm\s*4\b", r"nhóm\s*iv\b", r"nhóm\s*bốn\b"],
}

LOCATION_PATTERNS = [
    r"tại\s+([A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ\s]+)",
    r"ở\s+([A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ\s]+)",
]

CAPACITY_PATTERN = r"(\d+[\d\.,]*\s*(tấn|m3|m³|MW|KVA|triệu\s*sản\s*phẩm|nghìn\s*tấn)\s*/\s*(năm|ngày|tháng|h))"

INDUSTRY_PATTERNS = {
    "sản xuất giấy": [
        r"\bsản xuất\s+(?:bột\s+)?giấy\b",
        r"\bnhà máy\s+(?:bột\s+)?giấy\b",
        r"\bbột giấy\b",
    ],
    "dệt nhuộm": [r"\bdệt nhuộm\b", r"\bdệt may\b", r"\bnhuộm\b"],
    "chăn nuôi": [
        r"\bchăn nuôi\b",
        r"\btrang trại (?:lợn|bò)\b",
        r"\bgia súc\b",
    ],
    "khai thác khoáng sản": [
        r"\bkhai thác khoáng sản\b",
        r"\bmỏ (?:đá|cát)\b",
        r"\bkhai khoáng\b",
    ],
    "xử lý chất thải": [
        r"\bxử lý (?:rác|chất thải)\b",
        r"\bđốt rác\b",
        r"\bchôn lấp\b",
    ],
    "thủy điện": [r"\bthủy điện\b", r"\bnhà máy thủy điện\b"],
    "hóa chất": [r"\bhóa chất\b", r"\bsản xuất sơn\b", r"\bchất tẩy rửa\b"],
}


def extract_case_facts_node(state: GraphState) -> dict[str, Any]:
    """Extract project parameters from query and update the ongoing CaseFactSheet."""
    query = state.get("normalized_question", state.get("question", "")).lower()
    raw_sheet = state.get("case_fact_sheet", {})
    fact_sheet = CaseFactSheet(**raw_sheet) if isinstance(raw_sheet, dict) else raw_sheet

    updated = False

    # 1. Project group classification
    for group_name, patterns in GROUP_PATTERNS.items():
        if any(re.search(p, query) for p in patterns):
            fact_sheet.project_group = group_name  # type: ignore
            updated = True
            break

    # 2. Industry / Product detection
    for ind_name, patterns in INDUSTRY_PATTERNS.items():
        if any(re.search(pattern, query, re.IGNORECASE) for pattern in patterns):
            fact_sheet.industry = ind_name
            updated = True
            break

    # 3. Capacity detection
    cap_match = re.search(CAPACITY_PATTERN, query, re.IGNORECASE)
    if cap_match:
        fact_sheet.capacity = cap_match.group(1).strip()
        updated = True

    # 4. Location extraction
    for loc_pat in LOCATION_PATTERNS:
        loc_match = re.search(loc_pat, state.get("question", ""))
        if loc_match:
            loc = loc_match.group(1).strip().rstrip(".,")
            if len(loc) >= 3 and len(loc) <= 30:
                fact_sheet.location = loc
                updated = True
                break

    # 5. DTM / GPMT status
    if "đã có đtm" in query or "được phê duyệt đtm" in query:
        fact_sheet.has_dtm = True
        updated = True
    elif "chưa có đtm" in query or "chưa lập đtm" in query:
        fact_sheet.has_dtm = False
        updated = True

    if "đã có giấy phép môi trường" in query or "được cấp gpmt" in query:
        fact_sheet.has_gpmt = True
        updated = True

    if updated:
        logger.info("Updated CaseFactSheet: %s", fact_sheet.model_dump(exclude_none=True))

    return {
        "case_fact_sheet": fact_sheet.model_dump(),
    }
