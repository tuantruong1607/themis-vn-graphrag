"""The benchmark compares modes on the same questions and hides no failure."""

import copy

import pytest

from app.schemas import CitationItem, EvidenceItem
from evaluation.report import render_report
from evaluation.run_benchmark import run_benchmark

MODES = ["vector", "vector_cypher"]
CASES = [
    {"row_id": 1, "question": "q1", "question_type": "factoid", "evidence_ids": ["a"]},
    {"row_id": 2, "question": "q2", "question_type": "multi-hop", "evidence_ids": ["a"]},
    {"row_id": 3, "question": "q3", "question_type": "unanswerable", "evidence_ids": ["z"]},
]


def state(retrieved=("a",), cited=("a",), abstained=False):
    return {
        "retrieved_items": [EvidenceItem(evidence_id=e, content=e) for e in retrieved],
        "graded_items": [EvidenceItem(evidence_id=e, content=f"ctx-{e}") for e in retrieved],
        "citations": [CitationItem(evidence_id=e) for e in cited],
        "answer": "tra loi",
        "should_abstain": abstained,
        "trace": {"total_latency_ms": 10},
    }


class Execute:
    """Vector finds the gold first; graph ranks it second. Traps are refused."""

    def __init__(self, fail_on=()):
        self.calls, self.fail_on = [], set(fail_on)

    def __call__(self, question, retrieval_mode, top_k):
        self.calls.append((question, retrieval_mode))
        if (question, retrieval_mode) in self.fail_on:
            raise RuntimeError("mat mang")
        if question == "q3":
            return state(cited=(), abstained=True)
        return state(("a", "b") if retrieval_mode == "vector" else ("b", "a"))


class Judge:
    def __init__(self, result=None):
        self.calls, self.result = [], result

    def __call__(self, question, answer, contexts):
        self.calls.append((question, contexts))
        return self.result


@pytest.fixture
def run(tmp_path):
    def _run(execute, judge=None, cases=CASES, commit="c1", modes=MODES, llm="m1"):
        return run_benchmark(
            cases=cases,
            modes=modes,
            top_k=5,
            execute=execute,
            judge=judge or Judge({"faithfulness": 0.5, "relevance": 0.5}),
            checkpoint=tmp_path / "ck.json",
            commit=commit,
            settings={"llm_model": llm},
        )

    return _run


def test_every_mode_sees_the_same_questions(run):
    execute = Execute()
    result = run(execute)
    for mode in MODES:
        assert [q for q, m in execute.calls if m == mode] == ["q1", "q2", "q3"]
    assert result["summary"]["vector"]["hit_at_1"]["mean"] == 1.0
    assert result["summary"]["vector_cypher"]["hit_at_1"]["mean"] == 0.0
    assert result["summary"]["vector_cypher"]["hit_at_5"]["mean"] == 1.0
    assert result["deltas"]["vector_cypher"]["hit_at_1"]["mean"] == -1.0


def test_trap_questions_only_count_towards_abstention(run):
    summary = run(Execute())["summary"]["vector"]
    assert summary["hit_at_1"]["n"] == 2
    assert summary["correct_abstention"] == {"mean": 1.0, "lo": 1.0, "hi": 1.0, "n": 1}
    assert summary["false_abstention"]["mean"] == 0.0


def test_error_is_counted_not_scored(run):
    result = run(Execute(fail_on=[("q1", "vector_cypher")]))
    graph = result["summary"]["vector_cypher"]
    assert graph["errors"] == 1
    assert graph["hit_at_5"]["n"] == 1
    assert result["summary"]["vector"]["hit_at_5"]["n"] == 2
    assert result["deltas"]["vector_cypher"]["hit_at_5"]["n"] == 1


def test_all_errors_leave_metrics_missing(run):
    result = run(Execute(fail_on=[(c["question"], "vector_cypher") for c in CASES]))
    assert result["summary"]["vector_cypher"]["hit_at_1"] is None
    assert "không có dữ liệu" in render_report(result)


def test_refusals_are_not_judged(run):
    judge = Judge({"faithfulness": 0.5, "relevance": 0.5})
    result = run(Execute(), judge)
    assert "q3" not in [q for q, _ in judge.calls]
    assert judge.calls[0][1] == ["ctx-a", "ctx-b"]
    assert result["summary"]["vector"]["faithfulness"]["n"] == 2


def test_missing_judge_score_is_counted(run):
    summary = run(Execute(), Judge(None))["summary"]["vector"]
    assert summary["judge_missing"] == 2
    assert summary["faithfulness"] is None


def test_checkpoint_resumes_same_run(run):
    first = run(Execute())
    again = Execute()
    second = run(again)
    assert again.calls == []
    assert second["summary"] == first["summary"]


@pytest.mark.parametrize("change", ["questions", "commit", "modes", "model"])
def test_checkpoint_ignored_when_run_changes(run, change):
    run(Execute())
    execute = Execute()
    cases = copy.deepcopy(CASES)
    kwargs = {}
    if change == "questions":
        cases[0]["evidence_ids"] = ["b"]
    elif change == "commit":
        kwargs["commit"] = "c2"
    elif change == "model":
        kwargs["llm"] = "m2"
    else:
        kwargs["modes"] = ["vector"]
    run(execute, cases=cases, **kwargs)
    assert len(execute.calls) == 3 * len(kwargs.get("modes", MODES))


def test_errors_are_retried_on_resume(run):
    run(Execute(fail_on=[("q1", "vector")]))
    retry = Execute()
    result = run(retry)
    assert retry.calls == [("q1", "vector")]
    assert result["summary"]["vector"]["errors"] == 0


def test_report_shows_regression_as_negative(run):
    result = run(Execute())
    result["deltas"]["vector_cypher"]["hit_at_1"].update(mean=-0.725, lo=-0.85, hi=-0.6)
    text = render_report(result)
    assert "-72.5" in text
    assert "+-" not in text and "+ -" not in text


def test_report_flags_incomplete_run(run):
    assert "CHƯA HOÀN TẤT" in render_report(run(Execute(fail_on=[("q1", "vector")])))


def test_complete_report_has_no_warning(run):
    assert "CHƯA HOÀN TẤT" not in render_report(run(Execute()))


def test_report_names_the_measured_model(run):
    result = run(Execute(), llm="gpt-test")
    assert result["metadata"]["settings"] == {"llm_model": "gpt-test"}
    assert "gpt-test" in render_report(result)
