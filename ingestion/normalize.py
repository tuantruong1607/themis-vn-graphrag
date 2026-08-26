"""Normalize evidence contexts and generate stable SHA-256 evidence IDs.

This module processes raw records from data/raw/dataset.json:
1. Normalizes Vietnamese text (Unicode NFC, whitespace cleanup).
2. Deduplicates all evidence contexts across the corpus.
3. Assigns deterministic SHA-256 evidence IDs to each unique chunk.
4. Maintains bidirectional mapping between evidence IDs and dataset row IDs.
5. Saves processed chunks to data/processed/chunks.json and mapped dataset to
   data/processed/dataset_mapped.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from app.utils.vietnamese import normalize_vietnamese_text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.normalize")

DEFAULT_INPUT_FILE = Path("data/raw/dataset.json")
DEFAULT_CHUNKS_FILE = Path("data/processed/chunks.json")
DEFAULT_MAPPED_FILE = Path("data/processed/dataset_mapped.json")
DEFAULT_MANIFEST_FILE = Path("data/raw/corpus_manifest.json")


def compute_evidence_id(text: str) -> str:
    """Compute a deterministic SHA-256 evidence ID for normalized text."""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def process_dataset(
    input_file: Path = DEFAULT_INPUT_FILE,
    manifest_file: Path | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Process raw dataset and return (unique_chunks, mapped_records)."""
    if not input_file.exists():
        raise FileNotFoundError(f"Raw dataset file not found: {input_file}")

    with open(input_file, encoding="utf-8") as f:
        records: list[dict[str, Any]] = json.load(f)

    logger.info("Loaded %d raw records from '%s'.", len(records), input_file)

    manifest: dict[str, Any] = {}
    if manifest_file is not None:
        if not manifest_file.exists():
            raise FileNotFoundError(f"Corpus manifest file not found: {manifest_file}")
        with open(manifest_file, encoding="utf-8") as f:
            manifest = json.load(f)

    record_start = int(manifest.get("record_start", 0))
    record_end = int(manifest.get("record_end_exclusive", len(records)))
    if record_start < 0 or record_end > len(records) or record_start >= record_end:
        raise ValueError(
            "Invalid corpus manifest record range: "
            f"[{record_start}, {record_end}) for {len(records)} records"
        )

    next_record_prefix = str(manifest.get("next_record_question_prefix", "")).strip()
    if next_record_prefix and record_end < len(records):
        next_question = normalize_vietnamese_text(str(records[record_end].get("question", "")))
        if not next_question.casefold().startswith(next_record_prefix.casefold()):
            raise ValueError(
                "Corpus boundary guard failed: first excluded question does not start with "
                f"{next_record_prefix!r}"
            )

    source_metadata = {
        key: manifest[key]
        for key in (
            "law_id",
            "law_name",
            "document_number",
            "expected_article_count",
            "source_dataset",
            "official_source_url",
        )
        if key in manifest
    }
    selected_records = records[record_start:record_end]
    logger.info(
        "Selected %d records in source range [%d, %d) for corpus '%s'.",
        len(selected_records),
        record_start,
        record_end,
        source_metadata.get("law_name", "unspecified"),
    )

    chunks_by_id: dict[str, dict[str, Any]] = {}
    mapped_records: list[dict[str, Any]] = []
    total_raw_contexts = 0

    for row_id, record in enumerate(selected_records, start=record_start):
        question = normalize_vietnamese_text(str(record.get("question", "")))
        q_type = str(record.get("question_type", "unknown"))
        gt_answer = normalize_vietnamese_text(str(record.get("ground_truth_answer", "")))

        contexts = record.get("ground_truth_context", [])
        if isinstance(contexts, str):
            contexts = [contexts]

        row_evidence_ids: list[str] = []

        for ctx in contexts:
            cleaned_ctx = normalize_vietnamese_text(str(ctx))
            if not cleaned_ctx:
                continue

            total_raw_contexts += 1
            ev_id = compute_evidence_id(cleaned_ctx)

            if ev_id not in chunks_by_id:
                chunks_by_id[ev_id] = {
                    "evidence_id": ev_id,
                    "content": cleaned_ctx,
                    "source_row_ids": [row_id],
                    "char_length": len(cleaned_ctx),
                    "word_count": len(cleaned_ctx.split()),
                    **source_metadata,
                }
            else:
                if row_id not in chunks_by_id[ev_id]["source_row_ids"]:
                    chunks_by_id[ev_id]["source_row_ids"].append(row_id)

            if ev_id not in row_evidence_ids:
                row_evidence_ids.append(ev_id)

        mapped_records.append(
            {
                "row_id": row_id,
                "question": question,
                "question_type": q_type,
                "ground_truth_answer": gt_answer,
                "evidence_ids": row_evidence_ids,
                **source_metadata,
            }
        )

    unique_chunks = list(chunks_by_id.values())

    logger.info(
        "Normalization & Deduplication complete:\n"
        "  - Total raw contexts processed: %d\n"
        "  - Unique chunks generated: %d\n"
        "  - Deduplication reduction: %d (%.1f%%)\n"
        "  - Mapped dataset records: %d",
        total_raw_contexts,
        len(unique_chunks),
        total_raw_contexts - len(unique_chunks),
        ((total_raw_contexts - len(unique_chunks)) / total_raw_contexts * 100) if total_raw_contexts else 0,
        len(mapped_records),
    )

    # Invariant checks
    _validate_invariants(unique_chunks, mapped_records)

    return unique_chunks, mapped_records


def _validate_invariants(
    unique_chunks: list[dict[str, Any]], mapped_records: list[dict[str, Any]]
) -> None:
    """Verify strict data integrity and anti-leakage invariants."""
    # 1. Unique IDs
    ids = [c["evidence_id"] for c in unique_chunks]
    if len(ids) != len(set(ids)):
        raise ValueError("Invariant violation: Duplicate evidence IDs found!")

    # 2. Unique contents
    contents = [c["content"] for c in unique_chunks]
    if len(contents) != len(set(contents)):
        raise ValueError("Invariant violation: Duplicate chunk contents found!")

    # 3. No empty contents
    for c in unique_chunks:
        if not c["content"].strip():
            raise ValueError(f"Invariant violation: Empty content for chunk {c['evidence_id']}")

    # 4. Anti-leakage: ground_truth_answer must not be present in chunk objects
    for c in unique_chunks:
        if "ground_truth_answer" in c or "answer" in c:
            raise ValueError(f"Data leakage: answer found in chunk {c['evidence_id']}")

    logger.info("All data invariants verified successfully.")


def save_processed_data(
    unique_chunks: list[dict[str, Any]],
    mapped_records: list[dict[str, Any]],
    chunks_path: Path = DEFAULT_CHUNKS_FILE,
    mapped_path: Path = DEFAULT_MAPPED_FILE,
) -> None:
    """Save processed chunks and mapped dataset."""
    chunks_path.parent.mkdir(parents=True, exist_ok=True)
    mapped_path.parent.mkdir(parents=True, exist_ok=True)

    with open(chunks_path, "w", encoding="utf-8") as f:
        json.dump(unique_chunks, f, ensure_ascii=False, indent=2)
    logger.info("Saved %d unique chunks to '%s'.", len(unique_chunks), chunks_path)

    with open(mapped_path, "w", encoding="utf-8") as f:
        json.dump(mapped_records, f, ensure_ascii=False, indent=2)
    logger.info("Saved %d mapped records to '%s'.", len(mapped_records), mapped_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize legal evidence and deduplicate chunks.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_FILE, help="Path to raw dataset JSON.")
    parser.add_argument("--chunks-output", type=Path, default=DEFAULT_CHUNKS_FILE, help="Path to output chunks JSON.")
    parser.add_argument("--mapped-output", type=Path, default=DEFAULT_MAPPED_FILE, help="Path to output mapped dataset JSON.")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST_FILE,
        help="Path to corpus provenance/range manifest JSON.",
    )
    args = parser.parse_args()

    chunks, mapped = process_dataset(input_file=args.input, manifest_file=args.manifest)
    save_processed_data(
        unique_chunks=chunks,
        mapped_records=mapped,
        chunks_path=args.chunks_output,
        mapped_path=args.mapped_output,
    )


if __name__ == "__main__":
    main()
