"""Apply patch job handler — stub for Phase 1."""

from __future__ import annotations

import asyncpg
import structlog

logger = structlog.get_logger()


async def run(pool: asyncpg.Pool, job: dict, cfg: dict):
    """Apply an approved patch atomically."""
    job_id = job["id"]
    logger.info("apply_patch_job.start", job_id=str(job_id))
    # TODO: Phase 3
    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE jobs SET status = 'completed', completed_at = now() WHERE id = $1""",
            job_id,
        )
