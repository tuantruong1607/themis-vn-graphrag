"""Measure every retrieval mode end to end on the same golden questions.

    python -m evaluation.run_benchmark --modes vector vector_cypher

The first mode is the reference that deltas are computed against. A run resumes
from its checkpoint only while questions, modes, top_k, pipeline version,
commit and model settings are unchanged; failed cases are retried.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import logging
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from app.config import get_settings
from app.workflow import PIPELINE_VERSION, execute_pipeline
from evaluation.metrics import bootstrap_ci, citation_scores, judge_answer, paired_delta
from evaluation.report import render_report

logger = logging.getLogger("evaluation.run_benchmark")

QUESTIONS = Path("evaluation/test_ids.json")
REPORTS = Path("evaluation/reports")
METRICS = (
    "hit_at_1",
    "hit_at_5",
    "citation_f1",
    "correct_abstention",
    "false_abstention",
    "faithfulness",
    "relevance",
)


def _sha256(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _score_case(case: dict, state: dict, judge: Callable) -> dict[str, Any]:
    """Score one finished answer. Metrics that do not apply are left out."""
    retrieved = [item.evidence_id for item in state["retrieved_items"]]
    cited = [c.evidence_id for c in state["citations"]]
    abstained = bool(state["should_abstain"])
    record: dict[str, Any] = {
        "retrieved_ids": retrieved,
        "cited_ids": cited,
        "abstained": abstained,
        "answer": state["answer"],
        "latency_ms": state["trace"]["total_latency_ms"],
        "judge_missing": False,
    }
    metrics: dict[str, float] = {}
    if case["question_type"] == "unanswerable":
        metrics["correct_abstention"] = float(abstained)
    else:
        gold = set(case["evidence_ids"])
        metrics["hit_at_1"] = float(bool(gold & set(retrieved[:1])))
        metrics["hit_at_5"] = float(bool(gold & set(retrieved[:5])))
        metrics["citation_f1"] = citation_scores(cited, case["evidence_ids"])["f1"]
        metrics["false_abstention"] = float(abstained)
    if not abstained:
        contexts = [item.content for item in state["graded_items"]]
        scores = judge(case["question"], state["answer"], contexts)
        if scores is None:
            record["judge_missing"] = True
        else:
            metrics.update(scores)
    record["metrics"] = metrics
    return record


def _values(cases: list[dict], mode: str, metric: str) -> dict[int, float]:
    return {
        c["row_id"]: c["results"][mode]["metrics"][metric]
        for c in cases
        if metric in c["results"][mode].get("metrics", {})
    }


def _summarize(cases: list[dict], mode: str) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for metric in METRICS:
        values = list(_values(cases, mode, metric).values())
        if not values:
            summary[metric] = None
            continue
        lo, hi = bootstrap_ci(values)
        summary[metric] = {"mean": float(np.mean(values)), "lo": lo, "hi": hi, "n": len(values)}
    done = [c["results"][mode] for c in cases if "error" not in c["results"][mode]]
    latencies = [r["latency_ms"] for r in done]
    summary["latency_p50_ms"] = float(np.percentile(latencies, 50)) if latencies else None
    summary["latency_p95_ms"] = float(np.percentile(latencies, 95)) if latencies else None
    summary["errors"] = len(cases) - len(done)
    summary["judge_missing"] = sum(r["judge_missing"] for r in done)
    return summary


def _compare(cases: list[dict], base: str, other: str) -> dict[str, Any]:
    """Paired deltas over questions that both modes have a score for."""
    deltas: dict[str, Any] = {}
    for metric in METRICS:
        a, b = _values(cases, base, metric), _values(cases, other, metric)
        shared = a.keys() & b.keys()
        deltas[metric] = (
            paired_delta({k: a[k] for k in sorted(shared)}, {k: b[k] for k in sorted(shared)})
            if shared
            else None
        )
    return deltas


def _load_checkpoint(path: Path, run_key: str) -> dict[str, dict]:
    if not path.exists():
        return {}
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        logger.warning("Checkpoint %s is unreadable, starting fresh.", path)
        return {}
    if saved.get("run_key") != run_key:
        logger.info("Checkpoint belongs to a different run, starting fresh.")
        return {}
    return {k: v for k, v in saved["results"].items() if "error" not in v}


def _save_checkpoint(path: Path, run_key: str, results: dict[str, dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    payload = {"run_key": run_key, "results": results}
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def run_benchmark(
    cases: list[dict],
    modes: list[str],
    top_k: int,
    execute: Callable,
    judge: Callable,
    checkpoint: Path,
    commit: str,
    settings: dict[str, Any],
) -> dict[str, Any]:
    """Run every mode on every question and summarize what was measured.

    ``settings`` holds configuration the commit does not cover, such as model names.
    """
    questions_sha256 = _sha256(cases)
    run_key = _sha256([questions_sha256, modes, top_k, PIPELINE_VERSION, commit, settings])
    results = _load_checkpoint(checkpoint, run_key)

    for idx, case in enumerate(cases, start=1):
        for mode in modes:
            key = f"{case['row_id']}:{mode}"
            if key in results:
                continue
            logger.info("[%d/%d] row %s, %s", idx, len(cases), case["row_id"], mode)
            try:
                state = execute(question=case["question"], retrieval_mode=mode, top_k=top_k)
                node_errors = state["trace"].get("node_errors")
                if node_errors:
                    raise RuntimeError("; ".join(node_errors))
                results[key] = _score_case(case, state, judge)
            except Exception as exc:
                logger.exception("Row %s failed in mode %s", case["row_id"], mode)
                results[key] = {"error": f"{type(exc).__name__}: {exc}"}
            _save_checkpoint(checkpoint, run_key, results)

    records = [
        {**case, "results": {mode: results[f"{case['row_id']}:{mode}"] for mode in modes}}
        for case in cases
    ]
    return {
        "metadata": {
            "run_key": run_key,
            "commit": commit,
            "questions_sha256": questions_sha256,
            "pipeline_version": PIPELINE_VERSION,
            "settings": settings,
            "modes": modes,
            "top_k": top_k,
            "n_questions": len(cases),
            "evaluated_at": datetime.datetime.now(datetime.UTC).isoformat(),
        },
        "summary": {mode: _summarize(records, mode) for mode in modes},
        "deltas": {mode: _compare(records, modes[0], mode) for mode in modes[1:]},
        "cases": records,
    }


def _clean_commit() -> str:
    """Return HEAD, refusing to run when it does not describe the measured code."""
    # Reports are this script's own output, so they do not make the tree dirty.
    status = ["git", "status", "--porcelain", "--", ".", f":!{REPORTS.as_posix()}"]
    if subprocess.run(status, check=True, capture_output=True, text=True).stdout.strip():
        sys.exit("Còn thay đổi chưa commit. Hãy commit trước để báo cáo trỏ đúng code đã đo.")
    head = ["git", "rev-parse", "HEAD"]
    return subprocess.run(head, check=True, capture_output=True, text=True).stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modes", nargs="+", default=["vector", "vector_cypher"])
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--limit", type=int, help="smoke test on the first N questions")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    commit = _clean_commit()
    cases = json.loads(QUESTIONS.read_text(encoding="utf-8"))["test_cases"][: args.limit]
    # A smoke test must not overwrite the published report or its checkpoint.
    name = "benchmark" if args.limit is None else "benchmark_smoke"

    from app.core.llm import LLMClient

    llm = LLMClient()
    config = get_settings()
    settings = {
        name: getattr(config, name)
        for name in (
            "llm_model",
            "embedding_model",
            "embedding_dimensions",
            "corpus_record_end_exclusive",
        )
    }
    run = run_benchmark(
        cases=cases,
        modes=args.modes,
        top_k=args.top_k,
        execute=execute_pipeline,
        judge=lambda question, answer, contexts: judge_answer(question, answer, contexts, llm),
        checkpoint=REPORTS / f"{name}_checkpoint.json",
        commit=commit,
        settings=settings,
    )
    text = json.dumps(run, ensure_ascii=False, indent=2)
    (REPORTS / f"{name}.json").write_text(text, encoding="utf-8")
    (REPORTS / f"{name}.md").write_text(render_report(run), encoding="utf-8")
    logger.info("Wrote %s", REPORTS / f"{name}.md")
    if any(s["errors"] for s in run["summary"].values()):
        sys.exit("Có câu bị lỗi. Chạy lại cùng lệnh để thử lại các câu đó.")


if __name__ == "__main__":
    main()
