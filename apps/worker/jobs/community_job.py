"""Community detection job handler — stub for Phase 1."""

from __future__ import annotations

import asyncpg
import structlog

logger = structlog.get_logger()


async def run(pool: asyncpg.Pool, job: dict, cfg: dict):
    """Run community detection on the graph."""
    job_id = job["id"]
    logger.info("community_job.start", job_id=str(job_id))
    # TODO: Phase 5
    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE jobs SET status = 'completed', completed_at = now() WHERE id = $1""",
            job_id,
        )
