"""Dream session endpoints."""

from __future__ import annotations

from typing import Optional
from uuid import UUID, uuid4

import asyncpg
import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from apps.api.deps import get_db, require_graph_space_id
from packages.core.scheduler.job_queue import enqueue

logger = structlog.get_logger()
router = APIRouter(prefix="/v2/dream-sessions", tags=["dream"])


class StartDreamRequest(BaseModel):
    strategies: Optional[list[str]] = None
    max_cycles: int = 5
    max_tool_calls_per_cycle: int = 15
    strategy_mode: str = "round_robin"


@router.post(":start", status_code=201)
async def start_dream_session(
    body: StartDreamRequest,
    graph_space_id: UUID = Depends(require_graph_space_id),
    db: asyncpg.Connection = Depends(get_db),
):
    """Start a dream consolidation session."""
    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()

    session_id = uuid4()
    strategies = body.strategies or [
        "free_association", "contrastive", "temporal_bridge",
        "cross_domain", "orphan_adoption", "hub_remix", "leap", "narrative",
    ]

    import json
    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO dream_sessions
               (id, graph_space_id, status, strategies, strategy_mode, max_cycles, max_tool_calls_per_cycle)
               VALUES ($1, $2, 'idle', $3, $4, $5, $6)""",
            session_id, graph_space_id,
            json.dumps(strategies), body.strategy_mode,
            body.max_cycles, body.max_tool_calls_per_cycle,
        )

    # Queue dream job
    job_id = await enqueue(
        pool, graph_space_id, "dream",
        dream_session_id=session_id,
        steps=["DREAM_CYCLE"],
        step_weights=[10.0],
    )

    return {
        "session_id": str(session_id),
        "job_id": str(job_id),
        "status": "queued",
        "strategies": strategies,
    }


@router.get("/{session_id}")
async def get_dream_session(
    session_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """Get dream session details."""
    row = await db.fetchrow("SELECT * FROM dream_sessions WHERE id = $1", session_id)
    if not row:
        raise HTTPException(404, "Dream session not found")
    return dict(row)


@router.get("/{session_id}/proposals")
async def list_dream_proposals(
    session_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """List proposals from a dream session."""
    rows = await db.fetch(
        "SELECT * FROM dream_proposals WHERE session_id = $1 ORDER BY created_at",
        session_id,
    )
    return [dict(r) for r in rows]


@router.get("/{session_id}/events")
async def dream_session_events(
    session_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """SSE stream for dream session progress."""
    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()

    async def event_generator():
        from packages.dream.engine import DreamEngine
        from packages.config import get_config
        cfg = get_config()

        # Get session details
        async with pool.acquire() as conn:
            session = await conn.fetchrow(
                "SELECT * FROM dream_sessions WHERE id = $1", session_id
            )
        if not session:
            yield '{"event": "error", "data": {"error": "Session not found"}}\n\n'
            return

        engine = DreamEngine(pool, cfg)

        async for event in engine.run_session(
            session_id=session_id,
            graph_space_id=session["graph_space_id"],
            strategies=session["strategies"] if isinstance(session["strategies"], list) else [],
            max_cycles=session["max_cycles"],
            max_tool_calls=session["max_tool_calls_per_cycle"],
            strategy_mode=session["strategy_mode"],
        ):
            yield event.encode()

    return EventSourceResponse(event_generator())
