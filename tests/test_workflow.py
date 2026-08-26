"""Unit tests for LangGraph nodes, routing logic, and workflow compilation."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.core.llm import LLMClient
from app.nodes.abstain import abstain_node
from app.nodes.classify_query import classify_query_node
from app.nodes.grade_evidence import grade_evidence_node
from app.nodes.normalize_query import normalize_query_node
from app.nodes.validate_citations import validate_citations_node
from app.schemas import EvidenceItem
from app.state import GraphState
from app.workflow import build_graph, route_after_grading, route_after_validation


def test_workflow_compilation() -> None:
    app = build_graph()
    assert app is not None


def test_route_after_grading() -> None:
    state_abstain: GraphState = {
        "question": "test",
        "chat_history": "",
        "normalized_question": "test",
        "query_type": "factoid",
        "retrieval_mode": "vector",
        "top_k": 5,
        "retrieved_items": [],
        "graded_items": [],
        "citations": [],
        "answer": "",
        "grounded": False,
        "should_abstain": True,
        "retry_count": 0,
        "trace": {},
    }
    assert route_after_grading(state_abstain) == "abstain"

    state_proceed: GraphState = {
        **state_abstain,
        "should_abstain": False,
        "graded_items": [EvidenceItem(evidence_id="sha256:abc", content="content")],
    }
    assert route_after_grading(state_proceed) == "generate_answer"


def test_route_after_validation() -> None:
    state_valid: GraphState = {
        "question": "test",
        "chat_history": "",
        "normalized_question": "test",
        "query_type": "factoid",
        "retrieval_mode": "vector",
        "top_k": 5,
        "retrieved_items": [],
        "graded_items": [],
        "citations": [],
        "answer": "answer",
        "grounded": True,
        "should_abstain": False,
        "retry_count": 0,
        "trace": {},
    }
    assert route_after_validation(state_valid) == "finalize"

    state_invalid: GraphState = {
        **state_valid,
        "should_abstain": True,
    }
    assert route_after_validation(state_invalid) == "abstain"


def test_classify_counting_keyword() -> None:
    state: GraphState = {
        "question": "Có bao nhiêu điều luật về trách nhiệm tái chế?",
        "chat_history": "",
        "normalized_question": "Có bao nhiêu điều luật về trách nhiệm tái chế?",
        "query_type": "factoid",
        "retrieval_mode": "vector",
        "top_k": 5,
        "retrieved_items": [],
        "graded_items": [],
        "citations": [],
        "answer": "",
        "grounded": False,
        "should_abstain": False,
        "retry_count": 0,
        "trace": {},
    }
    res = classify_query_node(state)
    assert res["query_type"] == "structured_counting"


def test_validate_citations_rejects_hallucinated_ids() -> None:
    mock_llm = MagicMock(spec=LLMClient)
    mock_llm.extract_structured.return_value = {"grounded": "có"}

    # Real retrieved evidence has id sha256:111...
    valid_id = "sha256:" + "1" * 64
    fake_id = "sha256:" + "9" * 64

    state: GraphState = {
        "question": "test",
        "chat_history": "",
        "normalized_question": "test",
        "query_type": "factoid",
        "retrieval_mode": "vector",
        "top_k": 5,
        "retrieved_items": [],
        "graded_items": [EvidenceItem(evidence_id=valid_id, content="content")],
        "citations": [],
        "answer": f"Theo quy định [{fake_id}] cá nhân được phép hoạt động.",
        "grounded": False,
        "should_abstain": False,
        "retry_count": 0,
        "trace": {},
    }

    res = validate_citations_node(state, llm_client=mock_llm)
    assert res["should_abstain"] is True
    assert res["grounded"] is False
    assert len(res["citations"]) == 0


def test_abstain_node_content() -> None:
    state: GraphState = {
        "question": "test",
        "chat_history": "",
        "normalized_question": "test",
        "query_type": "factoid",
        "retrieval_mode": "vector",
        "top_k": 5,
        "retrieved_items": [],
        "graded_items": [],
        "citations": [],
        "answer": "",
        "grounded": False,
        "should_abstain": True,
        "retry_count": 0,
        "trace": {},
    }
    res = abstain_node(state)
    assert res["should_abstain"] is True
    assert "không chứa đủ căn cứ pháp lý" in res["answer"]
    assert "Thông tin cần bổ sung" in res["answer"]
    assert res["citations"] == []
