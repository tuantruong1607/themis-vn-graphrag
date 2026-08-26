"""Generate the fixed 60-question golden benchmark set for VietLegal GraphRAG.

Sampling policy:
- Stratified sampling with fixed seed (seed=42) for 100% reproducibility.
- 20 Factoid questions (direct lookups).
- 20 Multi-hop questions (requires 2+ evidence contexts for relational reasoning).
- 20 Unanswerable questions (evaluates safe refusal / zero-hallucination).
- Saves metadata and full benchmark test cases to evaluation/test_ids.json.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import logging
import random
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("evaluation.create_benchmark_set")

DEFAULT_MAPPED_FILE = Path("data/processed/dataset_mapped.json")
DEFAULT_BENCHMARK_FILE = Path("evaluation/test_ids.json")
DEFAULT_SEED = 42
TARGET_PER_CATEGORY = 20


def generate_benchmark_set(
    mapped_file: Path = DEFAULT_MAPPED_FILE,
    output_file: Path = DEFAULT_BENCHMARK_FILE,
    seed: int = DEFAULT_SEED,
    n_per_type: int = TARGET_PER_CATEGORY,
) -> dict[str, Any]:
    """Sample stratified benchmark records and save to JSON."""
    if not mapped_file.exists():
        raise FileNotFoundError(f"Processed mapped dataset not found: {mapped_file}")

    with open(mapped_file, encoding="utf-8") as f:
        records: list[dict[str, Any]] = json.load(f)

    logger.info("Loaded %d mapped records from '%s'.", len(records), mapped_file)

    # Group by category
    by_type: dict[str, list[dict[str, Any]]] = {
        "factoid": [],
        "multi-hop": [],
        "unanswerable": [],
    }

    for record in records:
        q_type = str(record.get("question_type", "unknown"))
        if q_type in by_type:
            by_type[q_type].append(record)
        else:
            logger.warning("Encountered unexpected question type: %s", q_type)

    logger.info(
        "Available population by type: factoid=%d, multi-hop=%d, unanswerable=%d",
        len(by_type["factoid"]),
        len(by_type["multi-hop"]),
        len(by_type["unanswerable"]),
    )

    # Deterministic sampling
    rng = random.Random(seed)
    sampled_test_cases: list[dict[str, Any]] = []

    for q_type in ["factoid", "multi-hop", "unanswerable"]:
        pop = by_type[q_type]
        if len(pop) < n_per_type:
            raise ValueError(f"Insufficient population for type '{q_type}': needed {n_per_type}, got {len(pop)}")

        # Sort first to ensure deterministic ordering regardless of dictionary iteration
        sorted_pop = sorted(pop, key=lambda x: x["row_id"])
        selected = rng.sample(sorted_pop, n_per_type)
        sampled_test_cases.extend(selected)
        logger.info("Sampled %d items for type '%s'.", len(selected), q_type)

    # Sort final test cases by row_id
    sampled_test_cases.sort(key=lambda x: x["row_id"])
    test_row_ids = [item["row_id"] for item in sampled_test_cases]

    # Calculate content hash for integrity verification
    payload_str = json.dumps(sampled_test_cases, sort_keys=True, ensure_ascii=False)
    integrity_sha256 = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()

    benchmark_bundle = {
        "metadata": {
            "name": "VietLegal-GraphRAG-60-Golden-Benchmark",
            "version": "1.0.0",
            "source_dataset": "NamSyntax/Vietnamese-Legal-QA-RAG",
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "random_seed": seed,
            "total_test_cases": len(sampled_test_cases),
            "distribution": {
                "factoid": n_per_type,
                "multi-hop": n_per_type,
                "unanswerable": n_per_type,
            },
            "integrity_sha256": integrity_sha256,
        },
        "test_row_ids": test_row_ids,
        "test_cases": sampled_test_cases,
    }

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(benchmark_bundle, f, ensure_ascii=False, indent=2)

    logger.info(
        "Successfully created benchmark set:\n"
        "  - Output file: %s\n"
        "  - Total test cases: %d\n"
        "  - Integrity SHA-256: %s",
        output_file,
        len(sampled_test_cases),
        integrity_sha256,
    )

    return benchmark_bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="Create fixed 60-question golden benchmark set.")
    parser.add_argument("--input", type=Path, default=DEFAULT_MAPPED_FILE, help="Path to mapped dataset JSON.")
    parser.add_argument("--output", type=Path, default=DEFAULT_BENCHMARK_FILE, help="Path to output test_ids JSON.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed for deterministic sampling.")
    parser.add_argument("--n-per-type", type=int, default=TARGET_PER_CATEGORY, help="Number of questions per category.")
    args = parser.parse_args()

    generate_benchmark_set(
        mapped_file=args.input,
        output_file=args.output,
        seed=args.seed,
        n_per_type=args.n_per_type,
    )


if __name__ == "__main__":
    main()
