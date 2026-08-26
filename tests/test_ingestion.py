"""Unit tests for dataset normalization and SHA-256 evidence IDs."""

from __future__ import annotations

import json

from ingestion.hierarchical_parser import HierarchicalLegalParser
from ingestion.normalize import compute_evidence_id, process_dataset


def test_evidence_id_deterministic() -> None:
    text1 = "Giấy phép môi trường là văn bản do cơ quan quản lý nhà nước có thẩm quyền cấp."
    text2 = "Giấy phép môi trường là văn bản do cơ quan quản lý nhà nước có thẩm quyền cấp."
    id1 = compute_evidence_id(text1)
    id2 = compute_evidence_id(text2)
    assert id1 == id2
    assert id1.startswith("sha256:")
    assert len(id1) == 7 + 64


def test_different_texts_produce_different_ids() -> None:
    id1 = compute_evidence_id("Văn bản số 1")
    id2 = compute_evidence_id("Văn bản số 2")
    assert id1 != id2


def test_manifest_limits_corpus_and_attaches_provenance(tmp_path) -> None:
    input_path = tmp_path / "dataset.json"
    manifest_path = tmp_path / "manifest.json"
    input_path.write_text(
        json.dumps(
            [
                {
                    "question": "Câu môi trường",
                    "ground_truth_context": ["Điều 1. Phạm vi điều chỉnh"],
                    "ground_truth_answer": "A",
                    "question_type": "factoid",
                },
                {
                    "question": "Câu doanh nghiệp",
                    "ground_truth_context": ["Điều 1. Doanh nghiệp"],
                    "ground_truth_answer": "B",
                    "question_type": "factoid",
                },
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(
            {
                "record_start": 0,
                "record_end_exclusive": 1,
                "law_id": "law:bvmt_2020",
                "law_name": "Luật Bảo vệ môi trường 2020",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    chunks, records = process_dataset(input_path, manifest_path)

    assert len(records) == 1
    assert len(chunks) == 1
    assert chunks[0]["law_id"] == "law:bvmt_2020"
    assert "Doanh nghiệp" not in chunks[0]["content"]


def test_hierarchy_parser_never_uses_list_index_as_article_number() -> None:
    parser = HierarchicalLegalParser()
    result = parser.parse_chunk(
        {
            "content": "Chủ dự án có trách nhiệm thực hiện các biện pháp bảo vệ môi trường.",
            "evidence_id": "sha256:test",
            "source_row_ids": [10],
        },
        index=300,
    )

    assert result["article_number"] is None
    assert result["article_id"] is None
    assert result["metadata_status"] == "unclassified"


def test_hierarchy_parser_ignores_next_article_at_excerpt_tail() -> None:
    parser = HierarchicalLegalParser()
    result = parser.parse_chunk(
        {
            "content": (
                "4. Ủy ban nhân dân cấp huyện thực hiện nhiệm vụ được giao. "
                "Điều 42. Căn cứ và thời điểm cấp giấy phép môi trường 1. Căn cứ cấp giấy phép."
            ),
            "evidence_id": "sha256:test-tail",
        },
        index=40,
    )

    assert result["article_number"] is None
    assert result["metadata_status"] == "unclassified"


def test_hierarchy_parser_accepts_explicit_article_heading() -> None:
    parser = HierarchicalLegalParser()
    result = parser.parse_chunk(
        {
            "content": (
                "Mục 4. GIẤY PHÉP MÔI TRƯỜNG Điều 39. Đối tượng phải có giấy phép môi trường "
                "1. Dự án đầu tư thuộc nhóm I, nhóm II và nhóm III."
            ),
            "evidence_id": "sha256:test-heading",
        },
        index=400,
    )

    assert result["article_number"] == 39
    assert result["article_title"] == "Đối tượng phải có giấy phép môi trường"
    assert result["metadata_status"] == "verified_heading"
