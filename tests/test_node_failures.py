"""A failed LLM check must close the gate and be visible to the benchmark."""

import pytest

import app.nodes.classify_query as classify
import app.nodes.grade_evidence as grade
import app.nodes.retrieve as retrieve
import app.nodes.validate_citations as validate
import app.workflow as workflow
from app.schemas import EvidenceItem, RetrievalMetadata, RetrievalResult
from evaluation.run_benchmark import run_benchmark

EID = "sha256:" + "1" * 64
ITEM = {"evidence_id": EID, "score": 0.9, "keep": True}


class StubLLM:
    def __init__(self, reply):
        self.reply = reply

    def extract_structured(self, prompt, system_prompt=""):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def run_grader(reply):
    items = [EvidenceItem(evidence_id=EID, content="c", score=0.95)]
    return grade.grade_evidence_node(
        {"question": "q", "retrieved_items": items, "trace": {}}, llm_client=StubLLM(reply)
    )


@pytest.mark.parametrize(
    "reply", [{}, TimeoutError("cham"), {"evaluations": None}, {"evaluations": []}]
)
def test_failed_grader_abstains_and_is_recorded(reply):
    res = run_grader(reply)
    assert res["should_abstain"] is True
    assert res["trace"]["node_errors"]


@pytest.mark.parametrize("score", [None, "cao"])
def test_malformed_score_does_not_override_insufficient(score):
    res = run_grader({"is_sufficient": False, "evaluations": [{**ITEM, "score": score}]})
    assert res["should_abstain"] is True
    assert "node_errors" not in res["trace"]


def test_malformed_score_keeps_a_relevant_item():
    res = run_grader({"is_sufficient": True, "evaluations": [{**ITEM, "score": None}]})
    assert [i.evidence_id for i in res["graded_items"]] == [EID]


OK = {
    "classify": {"query_type": "factoid"},
    "grade": {"evaluations": [ITEM], "is_sufficient": True},
    "validate": {"grounded": "có"},
}


@pytest.fixture
def benchmark(monkeypatch, tmp_path):
    """Run the real compiled graph with only retrieval and LLM replies stubbed."""

    class FakeVector:
        def __init__(self, settings=None): ...

        def retrieve(self, query, top_k=5):
            return RetrievalResult(
                items=[EvidenceItem(evidence_id=EID, content="c", score=0.95)],
                metadata=RetrievalMetadata(method="vector", top_k=top_k, latency_ms=1),
            )

    def _run(**replies):
        replies = {**OK, **replies}
        monkeypatch.setattr(retrieve, "VectorRetriever", FakeVector)
        monkeypatch.setattr(classify, "LLMClient", lambda: StubLLM(replies["classify"]))
        monkeypatch.setattr(grade, "LLMClient", lambda: StubLLM(replies["grade"]))
        monkeypatch.setattr(validate, "LLMClient", lambda: StubLLM(replies["validate"]))
        monkeypatch.setattr(
            "app.nodes.generate_answer.LLMClient",
            lambda: type("G", (), {"generate": lambda self, **kw: f"A [{EID}]"})(),
        )
        monkeypatch.setattr(workflow, "_COMPILED_APP", None)
        case = {"row_id": 1, "question": "q", "question_type": "factoid", "evidence_ids": [EID]}
        return run_benchmark(
            cases=[case],
            modes=["vector"],
            top_k=5,
            execute=workflow.execute_pipeline,
            judge=lambda *a: {"faithfulness": 1.0, "relevance": 1.0},
            checkpoint=tmp_path / "ck.json",
            commit="c",
            settings={},
        )["summary"]["vector"]

    return _run


def test_healthy_graph_answers_with_citation(benchmark):
    summary = benchmark()
    assert summary["errors"] == 0
    assert summary["citation_f1"]["mean"] == 1.0


@pytest.mark.parametrize(
    "broken",
    [{"grade": ConnectionError("mat mang")}, {"grade": {}}, {"validate": {}}, {"classify": {}}],
)
def test_failure_inside_a_node_is_a_benchmark_error(benchmark, broken):
    summary = benchmark(**broken)
    assert summary["errors"] == 1
    assert summary["hit_at_1"] is None
