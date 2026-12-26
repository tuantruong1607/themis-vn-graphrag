"""Citations must come from the model and be confirmed, or Themis abstains."""

from unittest.mock import MagicMock

import pytest

from app.nodes.validate_citations import validate_citations_node
from app.schemas import EvidenceItem

IDS = ["sha256:" + str(i) * 64 for i in range(1, 6)]
ITEMS = [EvidenceItem(evidence_id=e, content=f"noi-dung-{i}") for i, e in enumerate(IDS, 1)]


def validate(answer, verdict):
    llm = MagicMock()
    llm.extract_structured.return_value = verdict
    state = {"answer": answer, "graded_items": ITEMS}
    return validate_citations_node(state, llm_client=llm), llm


def test_answer_without_citation_abstains():
    res, _ = validate("Doanh nghiệp phải lưu hồ sơ.", {"grounded": "có"})
    assert res["should_abstain"] is True and res["citations"] == []


@pytest.mark.parametrize("verdict", [{}, {"grounded": "không"}, {"grounded": "???"}])
def test_unconfirmed_grounding_abstains(verdict):
    assert validate(f"A [{IDS[0]}]", verdict)[0]["should_abstain"] is True


def test_grounding_check_sees_every_evidence_item():
    _, llm = validate(f"A [{IDS[4]}]", {"grounded": "có"})
    assert "noi-dung-5" in llm.extract_structured.call_args.kwargs["prompt"]


def test_citations_keep_answer_order_without_duplicates():
    res, _ = validate(f"A [{IDS[2]}] B [{IDS[0]}] C [{IDS[2]}]", {"grounded": "có"})
    assert [c.evidence_id for c in res["citations"]] == [IDS[2], IDS[0]]
