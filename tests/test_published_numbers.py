"""Numbers quoted in report.md must come from a committed result file."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = json.loads(
    (ROOT / "evaluation/reports/retrieval_baseline_raw.json").read_text(encoding="utf-8")
)
REPORT = (ROOT / "report.md").read_text(encoding="utf-8")


def test_report_quotes_measured_retrieval_numbers():
    for mode in ("vector", "vector_cypher"):
        measured = RAW["summary"][mode]["overall_answerable"]
        for key in ("hit_at_1", "hit_at_5"):
            assert f"{measured[key] * 100:.1f}%" in REPORT


def test_correction_matches_the_archived_report():
    path = ROOT / "evaluation/reports/archive/ragas_full_eval_checkpoint.json"
    cases = json.loads(path.read_text(encoding="utf-8"))["results"].values()
    default = [
        c
        for c in cases
        if (c["ragas_scores"]["faithfulness"], c["ragas_scores"]["answer_relevance"]) == (0.95, 0.9)
    ]
    assert f"{len(default)}/{len(cases)} câu" in REPORT


def test_unsupported_claims_are_gone():
    current = REPORT.split("### 5.3. Đính chính")[0]
    for claim in ("97.5%", "94.0%", "88.5%", "92.0%", "85–90%", "Rò rỉ PII"):
        assert claim not in current
