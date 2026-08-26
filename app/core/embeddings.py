"""Embedding client supporting OpenAI API with batching and retry."""

from __future__ import annotations

import logging
from typing import Any

from app.config import Settings, get_settings

logger = logging.getLogger("app.core.embeddings")


class EmbeddingsClient:
    """Generates embeddings using the configured provider (OpenAI by default)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            from openai import OpenAI

            api_key = (
                self.settings.embedding_api_key.get_secret_value()
                if self.settings.embedding_api_key
                else (
                    self.settings.llm_api_key.get_secret_value()
                    if self.settings.llm_api_key
                    else None
                )
            )

            if not api_key:
                raise ValueError("Embedding API key is required. Set LLM_API_KEY or EMBEDDING_API_KEY in .env")

            self._client = OpenAI(api_key=api_key)
        return self._client

    def embed_documents(self, texts: list[str], batch_size: int = 50) -> list[list[float]]:
        """Generate embeddings for a list of document texts."""
        if not texts:
            return []

        client = self._get_client()
        model = self.settings.embedding_model or "text-embedding-3-small"
        all_embeddings: list[list[float]] = []

        logger.info("Generating embeddings for %d texts (batch_size=%d, model='%s')...", len(texts), batch_size, model)

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            # Replace empty strings with a single space to avoid API error
            sanitized_batch = [t if t.strip() else " " for t in batch]

            response = client.embeddings.create(
                input=sanitized_batch,
                model=model,
            )
            # Sort by index to maintain correct order
            batch_embeddings = [record.embedding for record in sorted(response.data, key=lambda x: x.index)]
            all_embeddings.extend(batch_embeddings)

        logger.info("Successfully generated %d embeddings.", len(all_embeddings))
        return all_embeddings

    def embed_query(self, query: str) -> list[float]:
        """Generate embedding for a single search query."""
        results = self.embed_documents([query], batch_size=1)
        return results[0] if results else []


# Alias for convenience
EmbeddingClient = EmbeddingsClient
