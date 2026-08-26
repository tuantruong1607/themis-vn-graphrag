"""PII Scrubber Guardrail Engine — Vietnam PDPL 2025 Compliant.

Integrates:
1. Tier 1: High-Speed Vietnam Specific Regex Scrubber (CCCD, Phone, MST/Tax Code, Bank Card, Email)
2. Tier 2: Microsoft Presidio Analyzer & Anonymizer for Multilingual NER (PERSON, LOCATION, EMAIL)
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any

logger = logging.getLogger("app.guardrails.pii")

# ---------------------------------------------------------
# Tier 1: Vietnam Specific PII Regular Expressions
# ---------------------------------------------------------
VN_PII_PATTERNS = {
    # 1. Căn cước công dân (12 số) & CMND 9 số có tiền tố
    "CCCD": re.compile(r"\b\d{12}\b"),
    "CMND": re.compile(r"\b(?:CMND|Chứng minh thư)[\s:]*(\d{9})\b", re.IGNORECASE),
    # 2. Số điện thoại di động Việt Nam (+84 hoặc 0 + đầu số 3, 5, 7, 8, 9 + 7 chữ số)
    "PHONE_VN": re.compile(r"(?:\+84|0)(?:3[2-9]|5[25689]|7[06-9]|8[1-9]|9[0-9])\d{7}\b"),
    # 3. Mã số thuế doanh nghiệp (10 số hoặc 13 số dạng 10 số + gạch nối + 3 số)
    "TAX_CODE": re.compile(r"\b\d{10}-\d{3}\b|\b\d{10}\b"),
    # 4. Số thẻ thanh toán / Thẻ ngân hàng (16 chữ số)
    "BANK_CARD": re.compile(r"\b(?:\d{4}[ -]?){3}\d{4}\b"),
    # 5. Địa chỉ Email
    "EMAIL": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,7}\b"),
}


class PIIScrubber:
    """Enterprise-grade PII Scrubber supporting Vietnam PDPL 2025."""

    def __init__(self, enable_presidio: bool = True) -> None:
        self.enable_presidio = enable_presidio
        self.analyzer = None
        self.anonymizer = None

        if self.enable_presidio:
            try:
                from presidio_analyzer import AnalyzerEngine
                from presidio_analyzer.nlp_engine import NlpEngineProvider
                from presidio_anonymizer import AnonymizerEngine

                nlp_configuration = {
                    "nlp_engine_name": "spacy",
                    "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
                }
                provider = NlpEngineProvider(nlp_configuration=nlp_configuration)
                nlp_engine = provider.create_engine()
                self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
                self.anonymizer = AnonymizerEngine()
                logger.info("Microsoft Presidio Analyzer & Anonymizer initialized with 'en_core_web_sm'.")
            except Exception as e:
                logger.warning("Presidio could not be initialized (%s). Falling back to Regex.", e)

    def scrub(self, text: str) -> dict[str, Any]:
        """Scrub PII from text using dual-tier Vietnam Regex + Presidio.

        Returns:
            dict containing:
            - sanitized_text: Text with PII redacted (e.g. [CCCD], [PHONE_VN])
            - detected_pii: List of detected PII entities
            - has_pii: True if any PII was scrubbed
            - latency_ms: Execution time in milliseconds
        """
        if not text:
            return {"sanitized_text": text, "detected_pii": [], "has_pii": False, "latency_ms": 0}

        t0 = time.perf_counter()
        detected_entities: list[dict[str, Any]] = []
        sanitized = text

        # 1. Tier 1: High-Speed Vietnam Specific Regex
        for pii_type, pattern in VN_PII_PATTERNS.items():
            for match in pattern.finditer(sanitized):
                matched_str = match.group(0)
                detected_entities.append({
                    "type": pii_type,
                    "value": matched_str,
                    "start": match.start(),
                    "end": match.end(),
                })
            sanitized = pattern.sub(f"[{pii_type}]", sanitized)

        # 2. Tier 2: Microsoft Presidio NER (Names, Organizations, Multilingual Entities)
        if self.analyzer and self.anonymizer:
            try:
                results = self.analyzer.analyze(text=sanitized, language="en")
                if results:
                    for res in results:
                        val = sanitized[res.start:res.end]
                        detected_entities.append({
                            "type": res.entity_type,
                            "value": val,
                            "start": res.start,
                            "end": res.end,
                        })
                    anonymized_res = self.anonymizer.anonymize(
                        text=sanitized,
                        analyzer_results=results,
                    )
                    sanitized = anonymized_res.text
            except Exception as e:
                logger.debug("Presidio anonymization step skipped: %s", e)

        latency_ms = int((time.perf_counter() - t0) * 1000)
        has_pii = len(detected_entities) > 0

        if has_pii:
            logger.info("PII Scrubber: detected %d sensitive entities in %d ms", len(detected_entities), latency_ms)

        return {
            "sanitized_text": sanitized,
            "detected_pii": detected_entities,
            "has_pii": has_pii,
            "latency_ms": latency_ms,
        }


# Singleton instance for high throughput
_GLOBAL_SCRUBBER: PIIScrubber | None = None


def get_pii_scrubber() -> PIIScrubber:
    """Get or initialize singleton PIIScrubber instance."""
    global _GLOBAL_SCRUBBER
    if _GLOBAL_SCRUBBER is None:
        _GLOBAL_SCRUBBER = PIIScrubber()
    return _GLOBAL_SCRUBBER
