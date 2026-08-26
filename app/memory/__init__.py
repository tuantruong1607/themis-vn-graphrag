"""Memory package for Themis VietLegal GraphRAG supporting 4 distinct memory tiers:
- Short-Term Memory (Conversational context, turn buffer, thread state)
- Long-Term Memory (User profiles, compliance preferences, archived cases)
- Episodic Memory (Case event logs, temporal snapshots, project fact sheets)
- Semantic Memory (General legal knowledge concepts & verified QA cache)
"""

from app.memory.episodic import EpisodicMemory, LegalEpisode
from app.memory.long_term import LongTermMemory, UserComplianceProfile
from app.memory.manager import MemoryManager, get_memory_manager
from app.memory.semantic import SemanticMemory
from app.memory.short_term import ShortTermMemory

__all__ = [
    "MemoryManager",
    "get_memory_manager",
    "ShortTermMemory",
    "LongTermMemory",
    "UserComplianceProfile",
    "EpisodicMemory",
    "LegalEpisode",
    "SemanticMemory",
]
