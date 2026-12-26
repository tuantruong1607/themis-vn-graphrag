"""Benchmark metrics must never invent a score."""

from unittest.mock import MagicMock

import pytest

from evaluation.metrics import bootstrap_ci, citation_scores, judge_answer, paired_delta


def test_citation_scores():
    assert citation_scores(["a", "b"], ["a", "c"]) == {"precision": 0.5, "recall": 0.5, "f1": 0.5}
    assert citation_scores([], ["a"])["f1"] == 0.0


def test_bootstrap_is_deterministic_and_ordered():
    values = [0.0, 1.0] * 20
    assert bootstrap_ci(values) == bootstrap_ci(values)
    lo, hi = bootstrap_ci(values)
    assert lo < 0.5 < hi


def test_paired_delta_can_be_negative():
    d = paired_delta({1: 1.0, 2: 1.0}, {1: 0.0, 2: 1.0})
    assert d["mean"] == -0.5 and d["n"] == 2


def test_paired_delta_rejects_different_questions():
    with pytest.raises(ValueError):
        paired_delta({1: 1.0}, {2: 1.0})


def test_judge_returns_both_scores_and_sees_all_contexts():
    llm = MagicMock()
    llm.extract_structured.return_value = {"faithfulness": 0.8, "relevance": 1}
    contexts = [f"doan-{i}" for i in range(6)]
    assert judge_answer("q", "a", contexts, llm) == {"faithfulness": 0.8, "relevance": 1.0}
    prompt = llm.extract_structured.call_args.kwargs["prompt"]
    assert all(c in prompt for c in contexts)


@pytest.mark.parametrize(
    "raw",
    [
        {},
        {"faithfulness": 0.9},
        {"faithfulness": "x", "relevance": 1},
        {"faithfulness": 1.4, "relevance": 1},
        {"faithfulness": float("nan"), "relevance": 1},
        {"faithfulness": True, "relevance": 1},
    ],
)
def test_bad_judge_output_is_missing_not_a_score(raw):
    llm = MagicMock()
    llm.extract_structured.return_value = raw
    assert judge_answer("q", "a", ["c"], llm) is None


def test_judge_exception_is_missing():
    llm = MagicMock()
    llm.extract_structured.side_effect = TimeoutError
    assert judge_answer("q", "a", ["c"], llm) is None
