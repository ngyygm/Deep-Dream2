"""entity_inspect tool — display entity details and version history."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog

logger = structlog.get_logger()


async def entity_inspect(
    arguments: dict[str, Any],
    graph_space_id: UUID,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Inspect an entity's details and version history.

    Args:
        arguments: {query, graph_space_id, entity_id}
        graph_space_id: Target graph space
        cfg: App configuration

    Returns:
        {entity, versions, relations}
    """
    query = arguments.get("query", "")

    logger.info("entity_inspect", query=query[:80])

    # Phase 1: Stub
    return {
        "entity": None,
        "versions": [],
        "relations": [],
        "message": f"Entity inspect for '{query}' — no results (full implementation in Phase 4)",
    }
