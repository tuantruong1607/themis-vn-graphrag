"""Neo4j client wrapper managing driver connections and Cypher query execution."""

from __future__ import annotations

import logging
import time
from typing import Any
from neo4j import GraphDatabase, Driver

from app.config import Settings, get_settings

logger = logging.getLogger("app.core.neo4j")


class Neo4jClient:
    """Manages the Neo4j driver connection and query execution lifecycle."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._driver: Driver | None = None

    def get_driver(self) -> Driver:
        """Get or initialize the Neo4j driver singleton."""
        if self._driver is None:
            uri = self.settings.neo4j_uri
            username = self.settings.neo4j_username
            password = (
                self.settings.neo4j_password.get_secret_value()
                if self.settings.neo4j_password
                else ""
            )

            if not uri or not username or not password:
                raise ValueError("Neo4j connection credentials are incomplete in settings.")

            logger.info("Initializing Neo4j driver for '%s'...", uri)
            self._driver = GraphDatabase.driver(
                uri,
                auth=(username, password),
                connection_timeout=self.settings.database_timeout_seconds,
                max_connection_lifetime=3600,
                keep_alive=True,
            )
        return self._driver

    def verify_connectivity(self) -> bool:
        """Verify connection to Neo4j database."""
        try:
            driver = self.get_driver()
            driver.verify_connectivity()
            logger.info("Successfully connected to Neo4j database.")
            return True
        except Exception as exc:
            logger.error("Failed to connect to Neo4j: %s", exc)
            return False

    def execute_query(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
        database: str | None = None,
        max_retries: int = 3,
    ) -> list[dict[str, Any]]:
        """Execute a read/write Cypher query with automatic retry on transient socket errors."""
        db = database or self.settings.neo4j_database
        last_err: Exception | None = None

        for attempt in range(1, max_retries + 1):
            try:
                driver = self.get_driver()
                with driver.session(database=db) as session:
                    result = session.run(query, parameters or {})
                    return [record.data() for record in result]
            except Exception as exc:
                last_err = exc
                logger.warning(
                    "Neo4j query attempt %d/%d failed with error: %s. Retrying in %.1fs...",
                    attempt,
                    max_retries,
                    exc,
                    0.5 * (2 ** (attempt - 1)),
                )
                # Reset driver on connection failure
                self.close()
                time.sleep(0.5 * (2 ** (attempt - 1)))

        logger.error("All %d Neo4j query attempts failed.", max_retries)
        if last_err:
            raise last_err
        return []

    def close(self) -> None:
        """Close the active driver instance."""
        if self._driver is not None:
            try:
                self._driver.close()
            except Exception:
                pass
            self._driver = None
            logger.info("Neo4j driver closed.")

    def __enter__(self) -> "Neo4jClient":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()
