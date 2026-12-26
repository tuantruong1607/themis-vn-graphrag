"""Comprehensive unit tests for the 4-tier Memory Subsystem (Short, Long, Episodic, Semantic)."""

from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path
import pytest

from app.memory.episodic import EpisodicMemory, LegalEpisode
from app.memory.long_term import LongTermMemory, UserComplianceProfile
from app.memory.manager import MemoryManager
from app.memory.semantic import SemanticMemory
from app.memory.short_term import ShortTermMemory
from app.nodes.extract_case_facts import extract_case_facts_node
from app.schemas import CitationItem, QueryResponse
from app.state import GraphState


def test_short_term_memory():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        mem = ShortTermMemory(db_path=db_path)

        # 1. Create Session
        sid = mem.create_session("Tư vấn Luật Môi trường")
        assert sid.startswith("sess_")

        # 2. Add Turns
        mid1 = mem.add_turn(sid, "user", "Thẩm quyền cấp GPMT của Bộ TN&MT?")
        mid2 = mem.add_turn(sid, "themis", "Bộ TN&MT cấp cho dự án Nhóm I...")
        assert mid1 and mid2

        # 3. Retrieve Messages & Recent History
        msgs = mem.get_messages(sid)
        assert len(msgs) == 2
        assert msgs[0]["role"] == "user"

        history = mem.get_recent_history(sid, max_turns=2)
        assert "Người dùng: Thẩm quyền cấp GPMT của Bộ TN&MT?" in history
        assert "Themis: Bộ TN&MT cấp cho dự án Nhóm I..." in history

        # 4. List & Delete
        sessions = mem.list_sessions()
        assert len(sessions) == 1
        assert sessions[0]["message_count"] == 2
        detail = mem.get_session(sid)
        assert detail is not None
        assert detail["title"] == "Tư vấn Luật Môi trường"
        assert detail["category"] == "Luật Bảo vệ môi trường"
        assert detail["message_count"] == 2

        assert mem.delete_session(sid) is True
        assert len(mem.get_messages(sid)) == 0
        assert mem.get_session(sid) is None


def test_short_term_memory_rejects_unknown_session_turn():
    with tempfile.TemporaryDirectory() as tmpdir:
        mem = ShortTermMemory(db_path=Path(tmpdir) / "test_memory.db")
        with pytest.raises(KeyError, match="Unknown session_id"):
            mem.add_turn("sess_missing", "user", "Không được tạo phiên ngầm")


def test_long_term_memory():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        mem = LongTermMemory(db_path=db_path)

        # 1. Default Profile
        prof = mem.get_profile("org_123")
        assert prof.user_id == "org_123"
        assert prof.organization_name == "Doanh nghiệp Mẫu"

        # 2. Update Profile
        prof.organization_name = "Tập đoàn Giấy & Năng lượng Xanh"
        prof.applicable_standards.append("QCVN 19:2009/BTNMT")
        mem.save_profile(prof)

        updated_prof = mem.get_profile("org_123")
        assert updated_prof.organization_name == "Tập đoàn Giấy & Năng lượng Xanh"
        assert "QCVN 19:2009/BTNMT" in updated_prof.applicable_standards

        # 3. Archive Case
        mem.archive_case(
            case_id="case_2026_01",
            title="Đánh giá ĐTM Nhà máy Giấy Đồng Nai",
            summary="Dự án 50.000 tấn/năm thuộc Nhóm I",
            key_conclusions="Bắt buộc lập báo cáo ĐTM trình Bộ TN&MT phê duyệt",
            user_id="org_123",
        )
        cases = mem.list_archived_cases("org_123")
        assert len(cases) == 1
        assert cases[0]["title"] == "Đánh giá ĐTM Nhà máy Giấy Đồng Nai"


def test_episodic_memory():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        mem = EpisodicMemory(db_path=db_path)

        episode = LegalEpisode(
            session_id="sess_env_01",
            event_type="project_consultation",
            title="Kiểm tra điều kiện cấp Giấy phép môi trường",
            case_facts={"project_group": "Nhóm I", "industry": "dệt nhuộm", "capacity": "10.000 tấn/năm"},
            summary="Tư vấn quy định tại Điều 39 và 41",
            legal_outcome="Đã xác thực căn cứ",
        )
        ep_id = mem.record_episode(episode)
        assert ep_id.startswith("ep_")

        episodes = mem.get_session_episodes("sess_env_01")
        assert len(episodes) == 1
        assert episodes[0].case_facts["industry"] == "dệt nhuộm"

        facts = mem.get_latest_case_facts("sess_env_01")
        assert facts["project_group"] == "Nhóm I"


def test_semantic_memory():
    class DummyEmbedder:
        def embed_query(self, text: str) -> list[float]:
            val = float(len(text))
            return [val, val * 0.5, 1.0, 2.0]

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_cache.db"
        mem = SemanticMemory(db_path=db_path, embedding_client=DummyEmbedder())

        q = "Thẩm quyền cấp Giấy phép môi trường của Bộ TN&MT?"
        ans = "Bộ TN&MT cấp cho dự án nhóm I [evidence_id: sha256:570aef1b]."
        citations = [CitationItem(evidence_id="sha256:570aef1b", score=0.92)]
        retrieval = {"method": "vector_cypher", "graph_hops": 1}

        # Store verified QA
        mem.store_verified_qa(q, ans, citations, retrieval, cache_key="2:vector")

        # Lookup
        assert mem.lookup(q, "2:vector_cypher") is None
        hit = mem.lookup(q, "2:vector")
        assert hit is not None
        assert hit.answer == ans
        assert hit.retrieval["cached"] is True


def test_record_turn_without_cache_key_stores_nothing_shared(tmp_path):
    class DummyEmbedder:
        def embed_query(self, text: str) -> list[float]:
            return [1.0, 2.0]

    db_path = tmp_path / "memory.db"
    semantic = SemanticMemory(db_path=tmp_path / "cache.db", embedding_client=DummyEmbedder())
    manager = MemoryManager(
        short_term=ShortTermMemory(db_path=db_path),
        long_term=LongTermMemory(db_path=db_path),
        episodic=EpisodicMemory(db_path=db_path),
        semantic=semantic,
    )

    manager.record_turn(
        session_id="",
        question="Điều này quy định gì?",
        answer="Điều 42...",
        citations=[CitationItem(evidence_id="sha256:abc")],
        retrieval={"method": "vector"},
        cache_key=None,
    )

    assert semantic.get_cache_stats()["total_cached_pairs"] == 0


def test_legacy_cache_rows_are_ignored(tmp_path):
    class DummyEmbedder:
        def embed_query(self, text: str) -> list[float]:
            return [1.0, 2.0]

    db_path = tmp_path / "cache.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE semantic_qa_cache (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "normalized_question TEXT NOT NULL, embedding_json TEXT NOT NULL, answer TEXT NOT NULL, "
            "citations_json TEXT NOT NULL, retrieval_json TEXT NOT NULL, "
            "hit_count INTEGER DEFAULT 1, created_at REAL NOT NULL)"
        )
        conn.execute(
            "INSERT INTO semantic_qa_cache (normalized_question, embedding_json, answer, "
            "citations_json, retrieval_json, created_at) VALUES ('q', ?, 'cũ', '[]', '{}', 0)",
            (json.dumps([1.0, 2.0]),),
        )

    mem = SemanticMemory(db_path=db_path, embedding_client=DummyEmbedder())

    assert mem.lookup("q", "2:vector") is None
    assert mem.get_cache_stats()["total_cached_pairs"] == 1


def test_memory_manager_integration():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        cache_path = Path(tmpdir) / "test_cache.db"

        class DummyEmbedder:
            def embed_query(self, text: str) -> list[float]:
                return [1.0, 2.0, 3.0, 4.0]

        manager = MemoryManager(
            short_term=ShortTermMemory(db_path=db_path),
            long_term=LongTermMemory(db_path=db_path),
            episodic=EpisodicMemory(db_path=db_path),
            semantic=SemanticMemory(db_path=cache_path, embedding_client=DummyEmbedder()),
        )

        sid = manager.short_term.create_session("Phiên kiểm tra tổng hợp")

        # Record a turn
        manager.record_turn(
            session_id=sid,
            question="Dự án sản xuất giấy công suất 50.000 tấn có cần ĐTM không?",
            answer="Căn cứ Điều 30, dự án thuộc Nhóm I bắt buộc phải lập ĐTM [evidence_id: sha256:abc].",
            citations=[CitationItem(evidence_id="sha256:abc", score=0.95)],
            retrieval={"method": "vector_cypher", "graph_hops": 1},
            case_facts={"project_group": "Nhóm I", "industry": "sản xuất giấy"},
            cache_key="2:vector_cypher",
            abstained=False,
        )

        # Verify cross-tier context loading
        ctx = manager.get_context_for_query(session_id=sid)
        assert "Dự án sản xuất giấy" in ctx["chat_history"]
        assert ctx["case_facts"]["project_group"] == "Nhóm I"
        assert ctx["user_profile"]["primary_domain"] == "Luật Bảo vệ môi trường 2020"


def test_memory_manager_caches_verified_answer_without_session():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_memory.db"
        cache_path = Path(tmpdir) / "test_cache.db"

        class DummyEmbedder:
            def embed_query(self, text: str) -> list[float]:
                return [1.0, 2.0, 3.0, 4.0]

        manager = MemoryManager(
            short_term=ShortTermMemory(db_path=db_path),
            long_term=LongTermMemory(db_path=db_path),
            episodic=EpisodicMemory(db_path=db_path),
            semantic=SemanticMemory(db_path=cache_path, embedding_client=DummyEmbedder()),
        )
        question = "Quy chuẩn kỹ thuật môi trường có bắt buộc áp dụng không?"
        answer = "Có, quy chuẩn kỹ thuật môi trường bắt buộc áp dụng."

        manager.record_turn(
            session_id="",
            question=question,
            answer=answer,
            citations=[CitationItem(evidence_id="sha256:abc", score=0.95)],
            retrieval={"method": "vector"},
            cache_key="2:vector",
            abstained=False,
        )

        hit = manager.semantic.lookup(question, "2:vector")
        assert hit is not None
        assert hit.answer == answer
        assert hit.retrieval["cached"] is True


def test_case_fact_extractor_does_not_treat_license_as_paper_industry():
    state: GraphState = {
        "question": "Thời hạn cấp giấy phép môi trường là bao nhiêu ngày?",
        "normalized_question": "Thời hạn cấp giấy phép môi trường là bao nhiêu ngày?",
        "case_fact_sheet": {},
    }
    result = extract_case_facts_node(state)
    assert result["case_fact_sheet"]["industry"] is None


def test_case_fact_extractor_detects_explicit_paper_manufacturing():
    state: GraphState = {
        "question": "Nhà máy sản xuất giấy công suất 50.000 tấn/năm cần giấy phép gì?",
        "normalized_question": "Nhà máy sản xuất giấy công suất 50.000 tấn/năm cần giấy phép gì?",
        "case_fact_sheet": {},
    }
    result = extract_case_facts_node(state)
    assert result["case_fact_sheet"]["industry"] == "sản xuất giấy"
