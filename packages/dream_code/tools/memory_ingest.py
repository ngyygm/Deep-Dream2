"""memory_ingest tool — store content as an episode and queue ingest job."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import structlog

from packages.core.scheduler.job_queue import enqueue

logger = structlog.get_logger()


async def memory_ingest(
    arguments: dict[str, Any],
    graph_space_id: UUID,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Ingest content into the memory system.

    Creates an episode record and queues an ingest job.

    Args:
        arguments: {content, graph_space_id, source, episode_type}
        graph_space_id: Target graph space
        cfg: App configuration

    Returns:
        {episode_id, job_id, status}
    """
    from packages.storage.postgres.connection import get_pool

    content = arguments.get("content", "")
    source = arguments.get("source", "dream-code")
    episode_type = arguments.get("episode_type", "narrative")

    pool = await get_pool()
    content_hash = hashlib.sha256(content.encode()).hexdigest()
    episode_id = uuid4()

    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """INSERT INTO episodes (id, graph_space_id, content, content_hash, source, episode_type, event_time, metadata)
                   VALUES ($1, $2, $3, $4, $5, $6, $7, $8)""",
                episode_id, graph_space_id, content, content_hash,
                source, episode_type, datetime.now(timezone.utc),
                json.dumps({}),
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

    logger.info("memory_ingest.queued", episode_id=str(episode_id), job_id=str(job_id))

    return {
        "episode_id": str(episode_id),
        "job_id": str(job_id),
        "status": "queued",
        "message": f"Content queued for ingestion ({len(content)} chars)",
    }
