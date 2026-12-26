"""Record node failures so that degraded answers are never mistaken for normal ones."""

from __future__ import annotations

from typing import Any


def record_node_error(trace: dict[str, Any], node: str, reason: object) -> None:
    """Append a failure to ``trace["node_errors"]``."""
    trace.setdefault("node_errors", []).append(f"{node}: {reason}")
