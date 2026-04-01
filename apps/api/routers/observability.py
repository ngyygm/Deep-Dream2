"""Observability endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2", tags=["observability"])


@router.get("/metrics")
async def metrics():
    return {"message": "Metrics — stub"}
