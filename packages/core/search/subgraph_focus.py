"""Subgraph focus — BFS graph traversal."""

from __future__ import annotations

from uuid import UUID

import structlog

logger = structlog.get_logger()


async def subgraph_focus(
    graph_repo,
    center_family_id: UUID,
    max_depth: int = 2,
    max_nodes: int = 50,
) -> dict:
    """Extract a focused subgraph around a center entity.

    Returns {nodes: [...], edges: [...], evidence: [...]}
    """
    result = await graph_repo.get_subgraph(
        center_family_id=center_family_id,
        max_depth=max_depth,
        max_nodes=max_nodes,
    )

    # Add center node
    center_node = await graph_repo.get_entity(center_family_id)
    if center_node and center_node not in result["nodes"]:
        result["nodes"].insert(0, center_node)

    # Gather evidence (episodes mentioning these entities)
    result["evidence"] = []  # Phase 4 stub

    return result
