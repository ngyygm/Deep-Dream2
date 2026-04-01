"""Subgraph focus endpoint (stub)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/subgraph", tags=["subgraph"])


@router.post(":focus")
async def subgraph_focus():
    """BFS subgraph extraction. (Stub)"""
    return {"message": "Subgraph focus — stub, will be implemented in Phase 4"}
