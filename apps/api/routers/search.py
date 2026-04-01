"""Search endpoints — hybrid search and subgraph focus."""

from __future__ import annotations

from uuid import UUID

import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from apps.api.deps import get_db, require_graph_space_id
import asyncpg

logger = structlog.get_logger()
router = APIRouter(prefix="/v2", tags=["search"])


class SearchRequest(BaseModel):
    query: str
    top_k: int = 20
    alpha: float = 0.5


class SubgraphFocusRequest(BaseModel):
    center_family_id: UUID
    max_depth: int = 2
    max_nodes: int = 50


@router.post("/search")
async def search(
    body: SearchRequest,
    graph_space_id: UUID = Depends(require_graph_space_id),
    db: asyncpg.Connection = Depends(get_db),
):
    """Hybrid search: BM25 + vector + RRF."""
    # Phase 4 stub: For now, do a simple ILIKE search
    rows = await db.fetch(
        """SELECT ef.id as family_id, ef.name, ev.content, ev.summary, ev.confidence
           FROM entity_families ef
           JOIN entity_versions ev ON ev.family_id = ef.id
           WHERE ef.graph_space_id = $1
           AND ev.valid_to IS NULL
           AND (ef.name ILIKE '%' || $2 || '%' OR ev.content ILIKE '%' || $2 || '%')
           ORDER BY ev.confidence DESC
           LIMIT $3""",
        graph_space_id, body.query, body.top_k,
    )
    results = [dict(r) for r in rows]
    return {
        "query": body.query,
        "results": results,
        "total": len(results),
    }


@router.post("/subgraph:focus")
async def subgraph_focus(
    body: SubgraphFocusRequest,
    graph_space_id: UUID = Depends(require_graph_space_id),
    db: asyncpg.Connection = Depends(get_db),
):
    """BFS subgraph extraction from center entity."""
    # Phase 4: Simple PG-based subgraph
    center_id = body.center_family_id

    # Get center entity
    center = await db.fetchrow(
        """SELECT ef.id, ef.name, ev.content, ev.summary
           FROM entity_families ef
           JOIN entity_versions ev ON ev.family_id = ef.id
           WHERE ef.id = $1 AND ef.graph_space_id = $2 AND ev.valid_to IS NULL""",
        center_id, graph_space_id,
    )

    if not center:
        return {"nodes": [], "edges": [], "evidence": []}

    # Get related entities via relations
    edges = await db.fetch(
        """SELECT rf.id, rf.entity1_family_id, rf.entity2_family_id,
                  rv.content, rv.summary
           FROM relation_families rf
           JOIN relation_versions rv ON rv.family_id = rf.id
           WHERE rf.graph_space_id = $1
           AND rv.valid_to IS NULL
           AND (rf.entity1_family_id = $2 OR rf.entity2_family_id = $2)
           LIMIT $3""",
        graph_space_id, center_id, body.max_nodes,
    )

    # Collect connected entity IDs
    connected_ids = set()
    for e in edges:
        connected_ids.add(e["entity1_family_id"])
        connected_ids.add(e["entity2_family_id"])

    # Fetch connected entities
    nodes = []
    if connected_ids:
        node_rows = await db.fetch(
            """SELECT ef.id, ef.name, ev.content, ev.summary
               FROM entity_families ef
               JOIN entity_versions ev ON ev.family_id = ef.id
               WHERE ef.id = ANY($1) AND ef.graph_space_id = $2 AND ev.valid_to IS NULL""",
            list(connected_ids), graph_space_id,
        )
        nodes = [dict(r) for r in node_rows]

    # Add center if not included
    if center and not any(n["id"] == center["id"] for n in nodes):
        nodes.insert(0, dict(center))

    return {
        "nodes": nodes,
        "edges": [dict(e) for e in edges],
        "evidence": [],
    }
