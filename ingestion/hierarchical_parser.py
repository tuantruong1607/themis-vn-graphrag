"""Parse legal chunks without inventing article or chapter metadata.

The source QA dataset contains excerpted chunks. Many excerpts start in the
middle of a clause and do not carry their article heading. Such chunks remain
explicitly unclassified until they can be aligned with an authoritative full
text; their list position must never be used as a legal article number.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any

from app.utils.vietnamese import normalize_vietnamese_text

logger = logging.getLogger("ingestion.hierarchical_parser")

ARTICLE_REGEX = re.compile(
    r"\bĐiều\s+(\d+)\s*[\.:]?\s*(.*?)(?=\s+\d+\.\s|$)",
    re.IGNORECASE,
)
CLAUSE_REGEX = re.compile(r"(?:^|\s)(\d+)\.\s+", re.IGNORECASE)
CHAPTER_REGEX = re.compile(
    r"\bChương\s+([IVXLCDM\d]+)\s*[\.:]?\s*(.*?)(?=\s+(?:Mục|Điều)\s+|$)",
    re.IGNORECASE,
)
CHUNK_PREFIX_REGEX = re.compile(r"^\[Chunk\s+\d+\]:\s*", re.IGNORECASE)
LEADING_HEADING_REGEX = re.compile(
    r"^(?:(?:Phần|Chương|Mục)\s+[IVXLCDM\d]+\s*[\.:]?\s*[^\n]*?\s+)*$",
    re.IGNORECASE,
)


def sha256_hash(text: str) -> str:
    cleaned = normalize_vietnamese_text(text)
    return "sha256:" + hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def _verified_article_match(content: str) -> re.Match[str] | None:
    """Return an article header only when it occurs at the start/heading area.

    An article mentioned after substantive clause text is usually the next
    article included at the tail of an excerpt and must not label the excerpt.
    """
    without_chunk_prefix = CHUNK_PREFIX_REGEX.sub("", content.strip())
    match = ARTICLE_REGEX.search(without_chunk_prefix)
    if match is None:
        return None

    prefix = without_chunk_prefix[: match.start()].strip()
    if not prefix:
        return match
    if match.start() <= 180 and LEADING_HEADING_REGEX.fullmatch(prefix + " "):
        return match
    return None


class HierarchicalLegalParser:
    """Enrich Vietnamese legal excerpts using verified, explicit headings only."""

    def __init__(
        self,
        default_law_name: str = "Luật Bảo vệ môi trường 2020",
        default_law_id: str = "law:bvmt_2020",
    ):
        self.default_law_name = default_law_name
        self.default_law_id = default_law_id

    def parse_chunk(self, raw_chunk: dict[str, Any], index: int) -> dict[str, Any]:
        """Enrich one chunk while preserving uncertainty in missing metadata."""
        content = normalize_vietnamese_text(str(raw_chunk.get("content", "")))
        evidence_id = raw_chunk.get("evidence_id", sha256_hash(content))
        source_rows = raw_chunk.get("source_row_ids", [index])
        law_id = str(raw_chunk.get("law_id") or self.default_law_id)
        law_name = str(raw_chunk.get("law_name") or self.default_law_name)
        without_chunk_prefix = CHUNK_PREFIX_REGEX.sub("", content)

        article_match = _verified_article_match(content)
        article_number: int | None = None
        article_title: str | None = None
        article_id: str | None = None
        if article_match:
            article_number = int(article_match.group(1))
            article_title = article_match.group(2).strip(" .:;") or None
            article_id = f"art:{law_id.split(':')[-1]}_{article_number}"

        chapter_match = CHAPTER_REGEX.search(without_chunk_prefix) if article_match else None
        if chapter_match and chapter_match.start() > article_match.start():
            chapter_match = None
        chapter_number = chapter_match.group(1).strip() if chapter_match else None
        chapter_title = chapter_match.group(2).strip(" .:;") if chapter_match else None
        chapter_id = (
            f"chap:{law_id.split(':')[-1]}_{chapter_number.lower()}"
            if chapter_number
            else None
        )

        clause_match = CLAUSE_REGEX.search(content)
        clause_number = int(clause_match.group(1)) if clause_match else None

        prefix_parts = [law_name]
        if chapter_number:
            chapter_label = f"Chương {chapter_number}"
            if chapter_title:
                chapter_label += f": {chapter_title}"
            prefix_parts.append(chapter_label)
        if article_number is not None:
            article_label = f"Điều {article_number}"
            if article_title:
                article_label += f": {article_title}"
            prefix_parts.append(article_label)
        if clause_number is not None and article_number is not None:
            prefix_parts.append(f"Khoản {clause_number}")

        metadata_status = "verified_heading" if article_number is not None else "unclassified"
        enriched_content = f"[{' > '.join(prefix_parts)}]\n{content}" if article_number else content

        return {
            "evidence_id": evidence_id,
            "law_id": law_id,
            "law_name": law_name,
            "document_number": raw_chunk.get("document_number"),
            "official_source_url": raw_chunk.get("official_source_url"),
            "metadata_status": metadata_status,
            "chapter_id": chapter_id,
            "chapter_number": chapter_number,
            "chapter_title": chapter_title or None,
            "article_id": article_id,
            "article_number": article_number,
            "article_title": article_title,
            "clause_number": clause_number,
            "raw_content": content,
            "enriched_content": enriched_content,
            "source_row_ids": source_rows,
        }

    def process_all_chunks(
        self,
        input_path: Path = Path("data/processed/chunks.json"),
        output_path: Path = Path("data/processed/hierarchical_chunks.json"),
    ) -> list[dict[str, Any]]:
        """Process all raw chunks into verified/explicit hierarchy metadata."""
        with open(input_path, encoding="utf-8") as f:
            raw_chunks = json.load(f)

        logger.info("Parsing %d chunks into hierarchical structures...", len(raw_chunks))
        parsed_items = [self.parse_chunk(chunk, idx) for idx, chunk in enumerate(raw_chunks)]

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(parsed_items, f, ensure_ascii=False, indent=2)

        verified_count = sum(item["metadata_status"] == "verified_heading" for item in parsed_items)
        logger.info(
            "Saved %d chunks to %s (%d verified article headings, %d unclassified).",
            len(parsed_items),
            output_path,
            verified_count,
            len(parsed_items) - verified_count,
        )
        return parsed_items


if __name__ == "__main__":
    HierarchicalLegalParser().process_all_chunks()
