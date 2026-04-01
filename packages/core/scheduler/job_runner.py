"""Job runner utilities — step execution helpers."""

from __future__ import annotations

from typing import Callable, Awaitable, Any
from uuid import UUID

import asyncpg
import structlog

from packages.core.scheduler.job_queue import update_step, update_job_status

logger = structlog.get_logger()

# Ingest pipeline steps
INGEST_STEPS = [
    ("CHUNK", 1.0),
    ("EXTRACT", 3.0),
    ("ALIGN", 2.0),
    ("PLAN", 1.5),
    ("APPLY", 1.0),
    ("PROJECT", 1.0),
]


async def run_ingest_pipeline(
    pool: asyncpg.Pool,
    job_id: UUID,
    episode_id: UUID,
    content: str,
    cfg: dict,
) -> None:
    """Run the full ingest pipeline for an episode.

    Steps: CHUNK → EXTRACT → ALIGN → PLAN → (awaiting_review) → APPLY → PROJECT
    """
    await update_job_status(pool, job_id, "running")

    for step_name, weight in INGEST_STEPS:
        await update_step(pool, job_id, step_name, "running")

        try:
            handler = STEP_HANDLERS.get(step_name)
            if handler:
                await handler(pool, job_id, episode_id, content, cfg)
            await update_step(pool, job_id, step_name, "completed", progress=1.0)
        except Exception as e:
            logger.error("job_runner.step_failed", job_id=str(job_id), step=step_name, error=str(e))
            await update_step(pool, job_id, step_name, "failed", error_message=str(e))
            await update_job_status(pool, job_id, "failed", error_message=f"Step {step_name} failed: {e}")
            return

    await update_job_status(pool, job_id, "completed")
    logger.info("job_runner.ingest_complete", job_id=str(job_id))


# Step handler stubs — Phase 3 will implement these
STEP_HANDLERS: dict[str, Callable[..., Awaitable[Any]]] = {}


async def _stub_step(pool, job_id, episode_id, content, cfg):
    """Placeholder for pipeline steps not yet implemented."""
    pass
