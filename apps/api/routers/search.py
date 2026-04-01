"""Search endpoint (stub)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/search", tags=["search"])


@router.post("")
async def search():
    """Hybrid search: BM25 + vector + RRF. (Stub)"""
    return {"message": "Search — stub, will be implemented in Phase 4"}
