"""FastAPI dependency injection."""

from __future__ import annotations

from typing import AsyncGenerator
from uuid import UUID

import asyncpg
import structlog
from fastapi import Depends, Header, HTTPException, Request

from packages.config import get_config

logger = structlog.get_logger()


async def get_db_pool() -> asyncpg.Pool:
    from packages.storage.postgres.connection import get_pool
    return await get_pool()


async def get_db(pool: asyncpg.Pool = Depends(get_db_pool)) -> asyncpg.Connection:
    async with pool.acquire() as conn:
        yield conn


def get_graph_space_id(
    request: Request,
    x_graph_space_id: UUID | None = Header(None, alias="X-Graph-Space-Id"),
) -> UUID | None:
    """Extract graph_space_id from header or query param."""
    if x_graph_space_id:
        return x_graph_space_id
    qp = request.query_params.get("graph_space_id")
    if qp:
        return UUID(qp)
    return None


def require_graph_space_id(
    graph_space_id: UUID | None = Depends(get_graph_space_id),
) -> UUID:
    """Require graph_space_id — raise 400 if missing."""
    if graph_space_id is None:
        raise HTTPException(status_code=400, detail="X-Graph-Space-Id header or graph_space_id query param required")
    return graph_space_id


def get_config_dep():
    return get_config()
