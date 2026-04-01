"""Projection job handler — stub for Phase 1."""

from __future__ import annotations

import asyncpg
import structlog

logger = structlog.get_logger()


async def run(pool: asyncpg.Pool, job: dict, cfg: dict):
    """Project current entity/relation versions to Neo4j + pgvector."""
    job_id = job["id"]
    logger.info("project_job.start", job_id=str(job_id))
    # TODO: Phase 4
    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE jobs SET status = 'completed', completed_at = now() WHERE id = $1""",
            job_id,
        )
