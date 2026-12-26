"""The grader's sufficiency verdict must decide whether Themis answers."""

from unittest.mock import MagicMock

import pytest

from app.nodes.grade_evidence import grade_evidence_node
from app.schemas import EvidenceItem
from app.utils.parsing import parse_bool

EID = "sha256:" + "1" * 64


def grade(keep, **extra):
    llm = MagicMock()
    llm.extract_structured.return_value = {
        "evaluations": [{"evidence_id": EID, "score": 0.9, "keep": keep}],
        **extra,
    }
    state = {
        "question": "q",
        "retrieved_items": [EvidenceItem(evidence_id=EID, content="c", score=0.9)],
    }
    return grade_evidence_node(state, llm_client=llm)


@pytest.mark.parametrize(
    "raw,expected",
    [
        (True, True),
        (False, False),
        ("true", True),
        ("False", False),
        ("Có", True),
        (" không ", False),
        (None, None),
        ("maybe", None),
        (1, None),
    ],
)
def test_parse_bool(raw, expected):
    assert parse_bool(raw) is expected


@pytest.mark.parametrize("flag", [False, "false"])
def test_insufficient_evidence_abstains(flag):
    assert grade(True, is_sufficient=flag)["should_abstain"] is True


def test_sufficient_evidence_proceeds():
    assert grade(True, is_sufficient=True)["should_abstain"] is False


def test_missing_flag_keeps_relevance_decision():
    assert grade(True)["should_abstain"] is False


def test_string_false_keep_is_dropped():
    assert grade("false", is_sufficient=True)["graded_items"] == []
