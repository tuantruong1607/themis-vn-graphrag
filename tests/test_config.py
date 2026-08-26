from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Environment, Settings


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValidationError, match="APP_DEBUG must be false"):
        Settings(
            _env_file=None,
            app_env=Environment.PRODUCTION,
            app_debug=True,
            neo4j_uri="neo4j+s://production.databases.neo4j.io",
        )


def test_runtime_secrets_are_required_before_serving() -> None:
    settings = Settings(_env_file=None)

    with pytest.raises(RuntimeError, match="NEO4J_URI"):
        settings.require_runtime_secrets()


def test_complete_runtime_configuration_is_accepted() -> None:
    settings = Settings(
        _env_file=None,
        neo4j_uri="neo4j://localhost:7687",
        neo4j_username="neo4j",
        neo4j_password="test-password",
        llm_api_key="test-key",
        llm_model="test-model",
        embedding_model="test-embedding-model",
    )

    settings.require_runtime_secrets()
    assert settings.default_retrieval_mode == "vector"
    assert settings.corpus_record_end_exclusive == 206
