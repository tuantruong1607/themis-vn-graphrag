"""Typed runtime configuration loaded from environment variables.

The public service must call ``settings.require_runtime_secrets()`` during
startup before accepting traffic.  This keeps configuration validation explicit
and lets isolated unit tests instantiate settings without real credentials.
"""

from __future__ import annotations

from enum import Enum
from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(str, Enum):
    """Supported deployment environments."""

    LOCAL = "local"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Application settings.

    Environment variables override values in a local ``.env`` file.  Hosting
    providers supply production and staging secrets through their secret store;
    no environment-specific secret file is committed to the repository.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Environment = Environment.LOCAL
    app_name: str = "VietLegal GraphRAG"
    app_version: str = "0.1.0"
    app_debug: bool = False
    log_level: str = "INFO"
    host: str = "0.0.0.0"
    port: int = Field(default=7860, ge=1, le=65535)

    neo4j_uri: str | None = None
    neo4j_username: str | None = None
    neo4j_password: SecretStr | None = None
    neo4j_database: str = "neo4j"

    llm_api_key: SecretStr | None = None
    llm_model: str = ""
    embedding_api_key: SecretStr | None = None
    embedding_model: str = ""
    embedding_dimensions: int = Field(default=1536, gt=0)

    default_retrieval_mode: str = "vector"
    default_top_k: int = Field(default=5, ge=1, le=10)
    corpus_record_end_exclusive: int = Field(default=206, gt=0)
    max_request_characters: int = Field(default=2000, ge=1)
    database_timeout_seconds: int = Field(default=10, ge=1, le=60)
    model_timeout_seconds: int = Field(default=30, ge=1, le=120)

    @model_validator(mode="after")
    def validate_environment_policy(self) -> "Settings":
        """Apply invariants that must never be relaxed in production."""
        if self.app_env is Environment.PRODUCTION and self.app_debug:
            raise ValueError("APP_DEBUG must be false when APP_ENV=production")
        if self.app_env is Environment.PRODUCTION and not self.neo4j_uri:
            raise ValueError("NEO4J_URI is required when APP_ENV=production")
        return self

    def require_runtime_secrets(self) -> None:
        """Fail fast if a deployed query service lacks required credentials."""
        required = {
            "NEO4J_URI": self.neo4j_uri,
            "NEO4J_USERNAME": self.neo4j_username,
            "NEO4J_PASSWORD": self.neo4j_password,
            "LLM_API_KEY": self.llm_api_key,
            "LLM_MODEL": self.llm_model,
            "EMBEDDING_MODEL": self.embedding_model,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            joined_names = ", ".join(missing)
            raise RuntimeError(f"Missing required runtime configuration: {joined_names}")


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide settings instance."""
    return Settings()
