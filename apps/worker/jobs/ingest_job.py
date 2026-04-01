"""Ingest job handler — stub for Phase 1."""

from __future__ import annotations

import asyncpg
import structlog

logger = structlog.get_logger()


async def run(pool: asyncpg.Pool, job: dict, cfg: dict):
    """Process an ingest job: CHUNK → EXTRACT → ALIGN → PLAN → AWAIT_REVIEW → APPLY → PROJECT."""
    job_id = job["id"]
    logger.info("ingest_job.start", job_id=str(job_id))

    # TODO: Phase 3 — implement full pipeline
    # 1. Create job steps
    # 2. Chunk episode content
    # 3. Extract entities/relations via LLM
    # 4. Align with existing entities
    # 5. Plan patches
    # 6. Set status to awaiting_review

    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE jobs SET status = 'completed', completed_at = now() WHERE id = $1""",
            job_id,
        )

    logger.info("ingest_job.done", job_id=str(job_id))
