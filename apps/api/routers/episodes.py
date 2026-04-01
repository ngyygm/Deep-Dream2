"""Episodes — ingest endpoint."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from uuid import UUID, uuid4

import asyncpg
import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from apps.api.deps import get_db, require_graph_space_id
from packages.core.scheduler.job_queue import enqueue

logger = structlog.get_logger()
router = APIRouter(prefix="/v2/episodes", tags=["episodes"])


class IngestRequest(BaseModel):
    content: str
    source: str = ""
    episode_type: str = "narrative"
    event_time: datetime | None = None
    metadata: dict = {}


class EpisodeResponse(BaseModel):
    episode_id: UUID
    job_id: UUID
    status: str


@router.post(":ingest", response_model=EpisodeResponse, status_code=201)
async def ingest_episode(
    body: IngestRequest,
    graph_space_id: UUID = Depends(require_graph_space_id),
    db: asyncpg.Connection = Depends(get_db),
):
    """Ingest content as an episode and queue an ingest job."""
    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()

    content_hash = hashlib.sha256(body.content.encode()).hexdigest()
    episode_id = uuid4()
    event_time = body.event_time or datetime.now(timezone.utc)

    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """INSERT INTO episodes (id, graph_space_id, content, content_hash, source, episode_type, event_time, metadata)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8)""",
                episode_id, graph_space_id, body.content, content_hash,
                body.source, body.episode_type, event_time,
                __import__('json').dumps(body.metadata),
            )

    # Queue ingest job with pipeline steps
    job_id = await enqueue(
        pool,
        graph_space_id,
        "ingest",
        episode_id=episode_id,
        steps=["CHUNK", "EXTRACT", "ALIGN", "PLAN", "APPLY", "PROJECT"],
        step_weights=[1.0, 3.0, 2.0, 1.5, 1.0, 1.0],
    )

    logger.info("episodes.ingest", episode_id=str(episode_id), job_id=str(job_id))

    return EpisodeResponse(
        episode_id=episode_id,
        job_id=job_id,
        status="queued",
    )


@router.get("")
async def list_episodes(
    graph_space_id: UUID = Depends(require_graph_space_id),
    limit: int = 50,
    db: asyncpg.Connection = Depends(get_db),
):
    """List episodes for a graph space."""
    rows = await db.fetch(
        """SELECT id, content_hash, source, episode_type, event_time, created_at
           FROM episodes WHERE graph_space_id = $1
           ORDER BY created_at DESC LIMIT $2""",
        graph_space_id, limit,
    )
    return [dict(r) for r in rows]


@router.get("/{episode_id}")
async def get_episode(
    episode_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """Get episode details."""
    row = await db.fetchrow("SELECT * FROM episodes WHERE id = $1", episode_id)
    if not row:
        from fastapi import HTTPException
        raise HTTPException(404, "Episode not found")
    return dict(row)
