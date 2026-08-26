"""Regression tests for evidence and session API behavior."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

import app.server as server


def test_query_rejects_unknown_session_before_workflow(monkeypatch) -> None:
    short_term = SimpleNamespace(session_exists=lambda _session_id: False)
    monkeypatch.setattr(server, "get_memory_manager", lambda: SimpleNamespace(short_term=short_term))
    workflow = MagicMock()
    monkeypatch.setattr(server, "run_workflow", workflow)

    with pytest.raises(HTTPException) as exc_info:
        server.execute_query(server.AskRequest(question="Điều 41?", session_id="sess_missing"))

    assert exc_info.value.status_code == 404
    workflow.assert_not_called()


def test_session_detail_includes_metadata(monkeypatch) -> None:
    short_term = SimpleNamespace(
        get_session=lambda _session_id: {
            "session_id": "sess_1",
            "title": "Hồ sơ ĐTM",
            "category": "Luật Bảo vệ môi trường",
            "created_at": 1.0,
            "updated_at": 2.0,
            "message_count": 0,
        },
        get_messages=lambda _session_id: [],
    )
    episodic = SimpleNamespace(get_latest_case_facts=lambda _session_id: {})
    monkeypatch.setattr(
        server,
        "get_memory_manager",
        lambda: SimpleNamespace(short_term=short_term, episodic=episodic),
    )

    result = server.get_short_term_session("sess_1")

    assert result["title"] == "Hồ sơ ĐTM"
    assert result["category"] == "Luật Bảo vệ môi trường"
    assert result["message_count"] == 0


def test_evidence_endpoint_returns_canonical_content(monkeypatch) -> None:
    evidence_id = "sha256:" + "a" * 64

    class FakeNeo4jClient:
        def __init__(self, settings=None):
            self.settings = settings

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def execute_query(self, _query, _params):
            return [
                {
                    "evidence_id": evidence_id,
                    "content": "Điều 41. Thẩm quyền cấp giấy phép môi trường",
                    "source_row_ids": [42],
                    "entities": ["Bộ Tài nguyên và Môi trường"],
                    "relationships": [],
                    "law_id": "law:bvmt_2020",
                    "law_name": "Luật Bảo vệ môi trường 2020",
                    "document_number": "72/2020/QH14",
                    "official_source_url": "https://vanban.chinhphu.vn/",
                    "metadata_status": "verified_heading",
                    "chapter_number": None,
                    "chapter_title": None,
                    "article_number": 41,
                    "article_title": "Thẩm quyền cấp giấy phép môi trường",
                    "clause_number": 1,
                }
            ]

    monkeypatch.setattr(server, "Neo4jClient", FakeNeo4jClient)
    monkeypatch.setattr(
        server,
        "_get_evidence_registry",
        lambda: {
            evidence_id: {
                "evidence_id": evidence_id,
                "raw_content": "Điều 41. Thẩm quyền cấp giấy phép môi trường",
                "source_row_ids": [42],
                "law_id": "law:bvmt_2020",
                "law_name": "Luật Bảo vệ môi trường 2020",
                "document_number": "72/2020/QH14",
                "official_source_url": "https://vanban.chinhphu.vn/",
                "metadata_status": "verified_heading",
                "chapter_number": None,
                "chapter_title": None,
                "article_number": 41,
                "article_title": "Thẩm quyền cấp giấy phép môi trường",
                "clause_number": 1,
            }
        },
    )
    result = server.get_evidence(evidence_id)

    assert result.content.startswith("Điều 41")
    assert result.article_number == 41
    assert result.document_number == "72/2020/QH14"


def test_evidence_endpoint_rejects_invalid_hash() -> None:
    with pytest.raises(HTTPException) as exc_info:
        server.get_evidence("not-a-hash")
    assert exc_info.value.status_code == 404
