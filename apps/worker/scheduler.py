"""Job scheduler — async worker pool with PG-based queue and advisory locks."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import structlog

logger = structlog.get_logger()

# Job type → handler mapping
JOB_HANDLERS: dict[str, str] = {
    "ingest": "apps.worker.jobs.ingest_job:run",
    "apply_patch": "apps.worker.jobs.apply_patch_job:run",
    "dream": "apps.worker.jobs.dream_job:run",
    "project": "apps.worker.jobs.project_job:run",
    "community": "apps.worker.jobs.community_job:run",
}


class Scheduler:
    def __init__(self, pool: asyncpg.Pool, cfg: dict[str, Any]):
        self.pool = pool
        self.concurrency = cfg.get("worker", {}).get("concurrency", 4)
        self.poll_interval = cfg.get("worker", {}).get("poll_interval", 1.0)
        self.cfg = cfg

    async def run(self, stop: asyncio.Event):
        """Main loop: poll PG for queued jobs, dispatch to workers."""
        logger.info("scheduler.starting", concurrency=self.concurrency)
        semaphore = asyncio.Semaphore(self.concurrency)
        tasks: set[asyncio.Task] = set()

        while not stop.is_set():
            # Poll for a queued job
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    """UPDATE jobs SET status = 'running', started_at = now()
                       WHERE id = (
                           SELECT id FROM jobs
                           WHERE status = 'queued'
                           ORDER BY created_at
                           FOR UPDATE SKIP LOCKED
                           LIMIT 1
                       )
                       RETURNING id, graph_space_id, job_type, episode_id, dream_session_id, patch_id""",
                )

            if row:
                job = dict(row)
                sem = semaphore
                task = asyncio.create_task(self._run_job(job, sem))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
            else:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=self.poll_interval)
                except asyncio.TimeoutError:
                    pass

        # Wait for running tasks
        if tasks:
            logger.info("scheduler.draining", tasks=len(tasks))
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _run_job(self, job: dict, semaphore: asyncio.Semaphore):
        async with semaphore:
            job_id = job["id"]
            job_type = job["job_type"]
            handler_path = JOB_HANDLERS.get(job_type)

            if not handler_path:
                await self._fail_job(job_id, f"Unknown job type: {job_type}")
                return

            try:
                module_path, func_name = handler_path.rsplit(":", 1)
                import importlib
                module = importlib.import_module(module_path)
                handler = getattr(module, func_name)
                await handler(self.pool, job, self.cfg)
                logger.info("scheduler.job_completed", job_id=str(job_id), job_type=job_type)
            except Exception as e:
                logger.error("scheduler.job_failed", job_id=str(job_id), error=str(e))
                await self._fail_job(job_id, str(e))

    async def _fail_job(self, job_id, error: str):
        async with self.pool.acquire() as conn:
            await conn.execute(
                """UPDATE jobs SET status = 'failed', error_message = $2, completed_at = now()
                   WHERE id = $1""",
                job_id, error,
            )
