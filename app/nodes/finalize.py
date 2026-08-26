"""Node: finalize — Consolidate final state, metadata, and execution trace."""

from __future__ import annotations

import logging
from typing import Any

from app.state import GraphState

logger = logging.getLogger("app.nodes.finalize")


def finalize_node(state: GraphState) -> dict[str, Any]:
    """Finalize the graph execution and record final summary trace."""
    trace = state.get("trace", {})
    trace["abstained"] = state.get("should_abstain", False)
    trace["citation_count"] = len(state.get("citations", []))
    trace["grounded"] = state.get("grounded", False)

    logger.info(
        "Finalize node: completed workflow (abstained=%s, citations=%d)",
        trace["abstained"],
        trace["citation_count"],
    )

    return {
        "trace": trace,
    }
