"""Download and cache the Vietnamese Legal QA RAG dataset from Hugging Face.

Dataset: NamSyntax/Vietnamese-Legal-QA-RAG
License: Apache-2.0
Split: train (420 records)
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from datasets import load_dataset

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingestion.load_dataset")

DATASET_NAME = "NamSyntax/Vietnamese-Legal-QA-RAG"
DEFAULT_OUTPUT_DIR = Path("data/raw")
DEFAULT_OUTPUT_FILE = DEFAULT_OUTPUT_DIR / "dataset.json"


def fetch_dataset(dataset_name: str = DATASET_NAME, split: str = "train") -> list[dict[str, Any]]:
    """Fetch the dataset from Hugging Face Hub."""
    logger.info("Fetching dataset '%s' (split='%s') from Hugging Face...", dataset_name, split)
    ds = load_dataset(dataset_name, split=split)
    records = [dict(row) for row in ds]
    logger.info("Successfully fetched %d records.", len(records))
    return records


def save_raw_dataset(records: list[dict[str, Any]], output_path: Path = DEFAULT_OUTPUT_FILE) -> Path:
    """Save raw dataset records to a JSON file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    logger.info("Saved %d records to '%s'.", len(records), output_path)
    return output_path


def analyze_dataset(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Calculate and log summary statistics for the dataset."""
    type_counts: dict[str, int] = {}
    context_counts: list[int] = []

    for i, row in enumerate(records):
        q_type = str(row.get("question_type", "unknown"))
        type_counts[q_type] = type_counts.get(q_type, 0) + 1

        contexts = row.get("ground_truth_context", [])
        if isinstance(contexts, list):
            context_counts.append(len(contexts))
        elif isinstance(contexts, str):
            context_counts.append(1 if contexts.strip() else 0)
        else:
            context_counts.append(0)

    stats = {
        "total_records": len(records),
        "question_types": type_counts,
        "avg_contexts_per_record": sum(context_counts) / len(context_counts) if context_counts else 0,
        "max_contexts": max(context_counts) if context_counts else 0,
        "min_contexts": min(context_counts) if context_counts else 0,
    }

    logger.info("Dataset summary statistics:")
    logger.info("  - Total records: %d", stats["total_records"])
    for q_type, count in type_counts.items():
        logger.info("  - Question type '%s': %d (%.1f%%)", q_type, count, (count / len(records)) * 100)
    logger.info("  - Avg contexts per question: %.2f", stats["avg_contexts_per_record"])

    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and cache NamSyntax/Vietnamese-Legal-QA-RAG dataset.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_FILE, help="Path to save output JSON file.")
    parser.add_argument("--dataset", type=str, default=DATASET_NAME, help="Hugging Face dataset identifier.")
    parser.add_argument("--split", type=str, default="train", help="Dataset split to download.")
    args = parser.parse_args()

    records = fetch_dataset(dataset_name=args.dataset, split=args.split)
    save_raw_dataset(records, output_path=args.output)
    analyze_dataset(records)


if __name__ == "__main__":
    main()
