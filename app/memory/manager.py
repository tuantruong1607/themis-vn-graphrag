"""Unified Memory Manager orchestrating all 4 memory tiers."""

from __future__ import annotations

import logging
from typing import Any

from app.memory.episodic import EpisodicMemory, LegalEpisode
from app.memory.long_term import LongTermMemory, UserComplianceProfile
from app.memory.semantic import SemanticMemory
from app.memory.short_term import ShortTermMemory

logger = logging.getLogger("app.memory.manager")


class MemoryManager:
    """Central Memory Manager combining Short-Term, Long-Term, Episodic, and Semantic memory tiers."""

    def __init__(
        self,
        short_term: ShortTermMemory | None = None,
        long_term: LongTermMemory | None = None,
        episodic: EpisodicMemory | None = None,
        semantic: SemanticMemory | None = None,
    ):
        self.short_term = short_term or ShortTermMemory()
        self.long_term = long_term or LongTermMemory()
        self.episodic = episodic or EpisodicMemory()
        self.semantic = semantic or SemanticMemory()

    def get_context_for_query(self, session_id: str, user_id: str = "default_user") -> dict[str, Any]:
        """Aggregate context across all memory tiers for query processing."""
        history = self.short_term.get_recent_history(session_id, max_turns=6) if session_id else ""
        profile = self.long_term.get_profile(user_id)
        latest_facts = self.episodic.get_latest_case_facts(session_id) if session_id else {}

        return {
            "chat_history": history,
            "user_profile": profile.model_dump(),
            "case_facts": latest_facts,
        }

    def record_turn(
        self,
        session_id: str,
        question: str,
        answer: str,
        citations: list[Any],
        retrieval: dict[str, Any],
        cache_key: str | None,
        case_facts: dict[str, Any] | None = None,
        abstained: bool = False,
    ) -> None:
        """Record the conversation turn across Short-Term, Episodic, and Semantic memory."""
        # 1. Short-Term and episodic memory require a real conversation session.
        if session_id:
            self.short_term.add_turn(
                session_id=session_id,
                role="user",
                content=question,
            )
            self.short_term.add_turn(
                session_id=session_id,
                role="themis",
                content=answer,
                citations=[c.model_dump() if hasattr(c, "model_dump") else c for c in citations],
                retrieval=retrieval,
            )

            # 2. Episodic Memory (if case facts exist)
            if case_facts:
                episode = LegalEpisode(
                    session_id=session_id,
                    title=question[:60],
                    case_facts=case_facts,
                    summary=answer[:120],
                    legal_outcome="Đã xác thực căn cứ" if not abstained else "Từ chối an toàn",
                )
                self.episodic.record_episode(episode)

        # 3. Semantic Memory (Store verified QA pairs unless the answer must not be shared)
        if cache_key and not abstained and citations:
            self.semantic.store_verified_qa(
                normalized_question=question,
                answer=answer,
                citations=citations,
                retrieval=retrieval,
                cache_key=cache_key,
            )


# Global Singleton Instance
_MEMORY_MANAGER = None


def get_memory_manager() -> MemoryManager:
    global _MEMORY_MANAGER
    if _MEMORY_MANAGER is None:
        _MEMORY_MANAGER = MemoryManager()
    return _MEMORY_MANAGER
