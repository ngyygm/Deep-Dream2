"""Job endpoints — status, listing, SSE events."""

from __future__ import annotations

import asyncio
from uuid import UUID

import asyncpg
import structlog
from fastapi import APIRouter, Depends, HTTPException
from sse_starlette.sse import EventSourceResponse

from apps.api.deps import get_db, require_graph_space_id
from packages.core.scheduler.job_queue import get_job, list_jobs
from packages.core.streaming.sse import SSEEvent, SSEEventType

logger = structlog.get_logger()
router = APIRouter(prefix="/v2/jobs", tags=["jobs"])


@router.get("")
async def list_jobs_endpoint(
    graph_space_id: UUID = Depends(require_graph_space_id),
    status: str | None = None,
    limit: int = 50,
    db: asyncpg.Connection = Depends(get_db),
):
    """List jobs for a graph space."""
    # Use pool from app state for queue operations
    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()
    jobs = await list_jobs(pool, graph_space_id, status, limit)
    return jobs


@router.get("/{job_id}")
async def get_job_endpoint(
    job_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """Get job details with steps."""
    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()
    job = await get_job(pool, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@router.get("/{job_id}/events")
async def job_events(
    job_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """SSE stream for job step progress updates."""
    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()

    async def event_generator():
        last_status = None
        last_steps = {}

        while True:
            job = await get_job(pool, job_id)
            if not job:
                yield SSEEvent(event="error", data={"error": "Job not found"}).encode()
                return

            # Check for status change
            current_status = job["status"]
            if current_status != last_status:
                yield SSEEvent(
                    event=f"job_{current_status}",
                    data={"job_id": str(job_id), "status": current_status},
                ).encode()
                last_status = current_status

            # Check for step updates
            for step in job.get("steps", []):
                step_key = step["name"]
                step_state = (step["status"], step["progress"])
                if step_key not in last_steps or last_steps[step_key] != step_state:
                    yield SSEEvent(
                        event=SSEEventType.JOB_STEP_UPDATE,
                        data={
                            "job_id": str(job_id),
                            "step": step["name"],
                            "status": step["status"],
                            "progress": step["progress"],
                        },
                    ).encode()
                    last_steps[step_key] = step_state

            # Overall progress
            steps = job.get("steps", [])
            if steps:
                total_weight = sum(s["weight"] for s in steps)
                progress = sum(s["weight"] * s["progress"] for s in steps) / total_weight if total_weight else 0
                yield SSEEvent(
                    event=SSEEventType.JOB_PROGRESS,
                    data={"job_id": str(job_id), "progress": round(progress, 4)},
                ).encode()

            # Terminal states
            if current_status in ("completed", "failed", "cancelled"):
                yield SSEEvent(event=SSEEventType.DONE, data={"status": current_status}).encode()
                return

            await asyncio.sleep(0.5)

    return EventSourceResponse(event_generator())
