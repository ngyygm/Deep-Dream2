"""Job endpoints (stub for Phase 1, SSE in Phase 2)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/jobs", tags=["jobs"])


@router.get("")
async def list_jobs():
    return {"message": "List jobs — stub"}


@router.get("/{job_id}")
async def get_job(job_id: str):
    return {"message": f"Get job {job_id} — stub"}


@router.get("/{job_id}/events")
async def job_events(job_id: str):
    """SSE stream for job progress. (Stub)"""
    return {"message": f"Job {job_id} events SSE — stub"}
