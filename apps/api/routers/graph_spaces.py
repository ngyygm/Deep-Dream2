"""Graph spaces CRUD."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
import asyncpg

from apps.api.deps import get_db
from packages.core.domain.models import GraphSpace

router = APIRouter(prefix="/v2/graph-spaces", tags=["graph-spaces"])


@router.post("", response_model=GraphSpace, status_code=201)
async def create_graph_space(
    body: GraphSpaceCreate,
    db: asyncpg.Connection = Depends(get_db),
):
    gs_id = uuid4()
    row = await db.fetchrow(
        """INSERT INTO graph_spaces (id, name, description)
           VALUES ($1, $2, $3) RETURNING *""",
        gs_id, body.name, body.description,
    )
    return dict(row)


@router.get("", response_model=list[GraphSpace])
async def list_graph_spaces(
    db: asyncpg.Connection = Depends(get_db),
):
    rows = await db.fetch("SELECT * FROM graph_spaces ORDER BY created_at DESC")
    return [dict(r) for r in rows]


@router.get("/{graph_space_id}", response_model=GraphSpace)
async def get_graph_space(
    graph_space_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    row = await db.fetchrow("SELECT * FROM graph_spaces WHERE id = $1", graph_space_id)
    if not row:
        from fastapi import HTTPException
        raise HTTPException(404, "Graph space not found")
    return dict(row)


# ── Request models ────────────────────────────────────────────
from pydantic import BaseModel

class GraphSpaceCreate(BaseModel):
    name: str
    description: str = ""
