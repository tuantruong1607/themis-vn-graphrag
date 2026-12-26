"""Pure metric functions for the benchmark. A missing score stays missing."""

from __future__ import annotations

import logging
import math

import numpy as np

from app.core.llm import LLMClient

logger = logging.getLogger("evaluation.metrics")

JUDGE_SYSTEM_PROMPT = "Bạn là giám khảo đánh giá hệ thống hỏi đáp pháp luật. Chỉ trả về JSON."


def citation_scores(cited: list[str], gold: list[str]) -> dict[str, float]:
    """Precision, recall and F1 of cited evidence IDs against the gold IDs."""
    cited_set, gold_set = set(cited), set(gold)
    hits = len(cited_set & gold_set)
    precision = hits / len(cited_set) if cited_set else 0.0
    recall = hits / len(gold_set) if gold_set else 0.0
    f1 = 2 * precision * recall / (precision + recall) if hits else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def bootstrap_ci(
    values: list[float], n_resamples: int = 2000, seed: int = 0
) -> tuple[float, float]:
    """95% percentile bootstrap interval of the mean."""
    data = np.asarray(values, dtype=float)
    if data.size == 0:
        raise ValueError("bootstrap_ci needs at least one value")
    rng = np.random.default_rng(seed)
    means = data[rng.integers(0, data.size, size=(n_resamples, data.size))].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def paired_delta(base: dict[int, float], other: dict[int, float]) -> dict[str, float]:
    """Mean of ``other - base`` over the same questions, with a 95% interval."""
    if base.keys() != other.keys():
        raise ValueError("paired_delta needs the same questions on both sides")
    diffs = [other[k] - base[k] for k in base]
    lo, hi = bootstrap_ci(diffs)
    return {"mean": float(np.mean(diffs)), "lo": lo, "hi": hi, "n": len(diffs)}


def _score(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) and 0.0 <= value <= 1.0 else None


def judge_answer(
    question: str, answer: str, contexts: list[str], llm: LLMClient
) -> dict[str, float] | None:
    """Score one answer with an LLM judge, or None when no valid score came back."""
    context = "\n---\n".join(contexts)
    prompt = f"""Chấm 2 chỉ số, mỗi chỉ số là một số từ 0 đến 1:

1. faithfulness: mọi thông tin trong Câu trả lời có suy ra được từ Ngữ cảnh không (1 = hoàn toàn, 0 = hoàn toàn bịa).
2. relevance: Câu trả lời có giải đáp trực tiếp Câu hỏi không (1 = đúng trọng tâm, 0 = lạc đề).

CÂU HỎI: {question}

NGỮ CẢNH:
{context}

CÂU TRẢ LỜI: {answer}

Trả về JSON đúng dạng:
{{"faithfulness": <số từ 0 đến 1>, "relevance": <số từ 0 đến 1>}}"""
    try:
        raw = llm.extract_structured(prompt=prompt, system_prompt=JUDGE_SYSTEM_PROMPT)
    except Exception as exc:
        logger.warning("Judge call failed, score left missing: %s", exc)
        return None
    faithfulness, relevance = _score(raw.get("faithfulness")), _score(raw.get("relevance"))
    if faithfulness is None or relevance is None:
        logger.warning("Judge returned no valid score: %r", raw)
        return None
    return {"faithfulness": faithfulness, "relevance": relevance}
