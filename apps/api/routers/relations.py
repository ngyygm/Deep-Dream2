"""Relations endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/relations", tags=["relations"])


@router.get("")
async def list_relations():
    return {"message": "List relations — stub"}
