"""Episodes — ingest endpoint (stub for Phase 1)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/episodes", tags=["episodes"])


@router.post(":ingest")
async def ingest_episode():
    """Ingest an episode and queue a job. (Stub)"""
    return {"message": "Episode ingest — stub, will be implemented in Phase 2"}
