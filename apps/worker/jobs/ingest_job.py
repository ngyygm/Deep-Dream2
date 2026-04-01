"""Ingest job handler — runs the full ingest pipeline."""

from __future__ import annotations

import asyncpg
import structlog

from packages.core.scheduler.job_queue import update_job_status, update_step
from packages.core.scheduler.job_runner import INGEST_STEPS

logger = structlog.get_logger()


async def run(pool: asyncpg.Pool, job: dict, cfg: dict):
    """Process an ingest job: CHUNK → EXTRACT → ALIGN → PLAN → AWAIT_REVIEW → APPLY → PROJECT."""
    job_id = job["id"]
    episode_id = job.get("episode_id")

    logger.info("ingest_job.start", job_id=str(job_id), episode_id=str(episode_id))

    await update_job_status(pool, job_id, "running")

    # Fetch episode content
    content = ""
    if episode_id:
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT content FROM episodes WHERE id = $1", episode_id)
            if row:
                content = row["content"]

    # Run each pipeline step
    for step_name, weight in INGEST_STEPS:
        await update_step(pool, job_id, step_name, "running")

        try:
            if step_name == "CHUNK":
                # Phase 3: Deterministic chunking
                logger.info("ingest_job.chunk", job_id=str(job_id), content_len=len(content))
                # For now: single chunk = whole content

            elif step_name == "EXTRACT":
                # Phase 3: LLM entity/relation extraction
                logger.info("ingest_job.extract", job_id=str(job_id))

            elif step_name == "ALIGN":
                # Phase 3: Entity alignment with existing
                logger.info("ingest_job.align", job_id=str(job_id))

            elif step_name == "PLAN":
                # Phase 3: Patch planning
                logger.info("ingest_job.plan", job_id=str(job_id))

            elif step_name == "APPLY":
                # Phase 3: Apply approved patches (for now auto-approve in stub)
                logger.info("ingest_job.apply", job_id=str(job_id))

            elif step_name == "PROJECT":
                # Phase 4: Project to Neo4j + pgvector
                logger.info("ingest_job.project", job_id=str(job_id))

            await update_step(pool, job_id, step_name, "completed", progress=1.0)

        except Exception as e:
            logger.error("ingest_job.step_failed", job_id=str(job_id), step=step_name, error=str(e))
            await update_step(pool, job_id, step_name, "failed", error_message=str(e))
            await update_job_status(pool, job_id, "failed", error_message=f"Step {step_name} failed: {e}")
            return

    await update_job_status(pool, job_id, "completed")
    logger.info("ingest_job.done", job_id=str(job_id))
