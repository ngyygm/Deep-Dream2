"""Job queue — PostgreSQL-based async job queue."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

import asyncpg
import structlog

logger = structlog.get_logger()


async def enqueue(
    pool: asyncpg.Pool,
    graph_space_id: UUID,
    job_type: str,
    *,
    episode_id: Optional[UUID] = None,
    dream_session_id: Optional[UUID] = None,
    patch_id: Optional[UUID] = None,
    steps: Optional[list[str]] = None,
    step_weights: Optional[list[float]] = None,
) -> UUID:
    """Create a job in queued status with optional steps."""
    job_id = uuid4()
    step_names = steps or []
    weights = step_weights or [1.0] * len(step_names)

    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """INSERT INTO jobs (id, graph_space_id, job_type, status, episode_id, dream_session_id, patch_id)
                   VALUES ($1, $2, $3, 'queued', $4, $5, $6)""",
                job_id, graph_space_id, job_type, episode_id, dream_session_id, patch_id,
            )
            for i, name in enumerate(step_names):
                step_id = uuid4()
                weight = weights[i] if i < len(weights) else 1.0
                await conn.execute(
                    """INSERT INTO job_steps (id, job_id, name, status, weight)
                       VALUES ($1, $2, $3, 'pending', $4)""",
                    step_id, job_id, name, weight,
                )

    logger.info("job_queue.enqueue", job_id=str(job_id), job_type=job_type, steps=step_names)
    return job_id


async def get_job(pool: asyncpg.Pool, job_id: UUID) -> Optional[dict]:
    """Get job details with steps."""
    async with pool.acquire() as conn:
        job = await conn.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id)
        if not job:
            return None
        steps = await conn.fetch(
            "SELECT * FROM job_steps WHERE job_id = $1 ORDER BY name",
            job_id,
        )
        result = dict(job)
        result["steps"] = [dict(s) for s in steps]
        return result


async def update_job_status(
    pool: asyncpg.Pool,
    job_id: UUID,
    status: str,
    error_message: str = "",
) -> None:
    """Update job status."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        if status == "running":
            await conn.execute(
                "UPDATE jobs SET status = $2, started_at = $3 WHERE id = $1",
                job_id, status, now,
            )
        elif status in ("completed", "failed", "cancelled"):
            await conn.execute(
                "UPDATE jobs SET status = $2, completed_at = $3, error_message = $4 WHERE id = $1",
                job_id, status, now, error_message,
            )
        else:
            await conn.execute(
                "UPDATE jobs SET status = $2 WHERE id = $1",
                job_id, status,
            )


async def update_step(
    pool: asyncpg.Pool,
    job_id: UUID,
    step_name: str,
    status: str,
    progress: float = 0.0,
    error_message: str = "",
) -> None:
    """Update a job step's status and progress."""
    now = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        if status == "running":
            await conn.execute(
                """UPDATE job_steps SET status = $3, progress = $4, started_at = $5
                   WHERE job_id = $1 AND name = $2""",
                job_id, step_name, status, progress, now,
            )
        elif status in ("completed", "failed", "skipped"):
            await conn.execute(
                """UPDATE job_steps SET status = $3, progress = $4, completed_at = $5, error_message = $6
                   WHERE job_id = $1 AND name = $2""",
                job_id, step_name, status, progress, now, error_message,
            )
        else:
            await conn.execute(
                "UPDATE job_steps SET progress = $3 WHERE job_id = $1 AND name = $2",
                job_id, step_name, progress,
            )


async def list_jobs(
    pool: asyncpg.Pool,
    graph_space_id: UUID,
    status: Optional[str] = None,
    limit: int = 50,
) -> list[dict]:
    """List jobs for a graph space."""
    async with pool.acquire() as conn:
        if status:
            rows = await conn.fetch(
                """SELECT * FROM jobs WHERE graph_space_id = $1 AND status = $2
                   ORDER BY created_at DESC LIMIT $3""",
                graph_space_id, status, limit,
            )
        else:
            rows = await conn.fetch(
                """SELECT * FROM jobs WHERE graph_space_id = $1
                   ORDER BY created_at DESC LIMIT $2""",
                graph_space_id, limit,
            )
        return [dict(r) for r in rows]
