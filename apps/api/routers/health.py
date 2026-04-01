"""Health check endpoint."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/v2/health")
async def health():
    return {"status": "ok"}
