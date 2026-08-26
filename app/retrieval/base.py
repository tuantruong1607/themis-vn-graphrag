"""Base retriever interface and protocol."""

from __future__ import annotations

from abc import ABC, abstractmethod
from app.schemas import RetrievalResult


class BaseRetriever(ABC):
    """Abstract base class for all retrievers in VietLegal GraphRAG."""

    @abstractmethod
    def retrieve(self, query: str, top_k: int = 5) -> RetrievalResult:
        """Retrieve relevant legal evidence items for a given natural language query."""
        raise NotImplementedError
