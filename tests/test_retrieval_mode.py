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


class FakeMemory:
    """Remembers how the workflow used the shared answer cache."""

    def __init__(self, history="", facts=None):
        self.context = {"chat_history": history, "case_facts": facts or {}}
        self.lookups, self.stored = [], []
        self.semantic = self

    def get_context_for_query(self, session_id, user_id):
        return self.context

    def lookup(self, question, cache_key):
        self.lookups.append(cache_key)

    def record_turn(self, **kwargs):
        self.stored.append(kwargs["cache_key"])


def _run_with(monkeypatch, memory, **kwargs):
    class FakeGraph:
        def invoke(self, state):
            return {**state, "answer": "xong"}

    monkeypatch.setattr(workflow, "get_workflow_app", FakeGraph)
    monkeypatch.setattr(workflow, "get_memory_manager", lambda: memory)
    workflow.run_workflow("q", **kwargs)


def test_cache_key_covers_version_mode_and_top_k(monkeypatch):
    memory = FakeMemory()
    _run_with(monkeypatch, memory, retrieval_mode="vector", top_k=3)
    key = f"{workflow.PIPELINE_VERSION}:vector:3"
    assert memory.lookups == [key] and memory.stored == [key]


def test_answers_that_depend_on_a_conversation_are_not_shared(monkeypatch):
    for memory in (FakeMemory(history="ve Dieu 42"), FakeMemory(facts={"industry": "giay"})):
        _run_with(monkeypatch, memory, session_id="s")
        assert memory.lookups == [] and memory.stored == [None]
