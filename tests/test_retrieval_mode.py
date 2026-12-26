"""Retrieval defaults and the memory-free pipeline used by benchmarks."""

import app.nodes.retrieve as retrieve
import app.workflow as workflow
from app.schemas import RetrievalMetadata, RetrievalResult


def test_adaptive_uses_vector_retriever(monkeypatch):
    class FakeVector:
        def __init__(self, settings=None): ...

        def retrieve(self, query, top_k=5):
            return RetrievalResult(
                metadata=RetrievalMetadata(method="vector", top_k=top_k, latency_ms=1)
            )

    class ForbiddenGraph:
        def __init__(self, settings=None):
            raise AssertionError("adaptive must not use graph retrieval")

    monkeypatch.setattr(retrieve, "VectorRetriever", FakeVector)
    monkeypatch.setattr(retrieve, "VectorCypherRetriever", ForbiddenGraph)

    res = retrieve.retrieve_node({"question": "q", "retrieval_mode": "adaptive", "trace": {}})

    assert res["trace"]["retrieval_method"] == "vector"


def test_execute_pipeline_does_not_touch_memory(monkeypatch):
    class FakeGraph:
        def invoke(self, state):
            return {**state, "answer": "xong"}

    def forbidden():
        raise AssertionError("memory must not be used")

    monkeypatch.setattr(workflow, "get_workflow_app", FakeGraph)
    monkeypatch.setattr(workflow, "get_memory_manager", forbidden)

    state = workflow.execute_pipeline("q", retrieval_mode="vector", top_k=3)

    assert state["answer"] == "xong"
    assert state["top_k"] == 3
    assert state["trace"]["request_id"]
    assert state["trace"]["total_latency_ms"] >= 0
