"""Dream session endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/dream-sessions", tags=["dream"])


@router.post(":start")
async def start_dream_session():
    return {"message": "Start dream session — stub"}


@router.get("/{session_id}")
async def get_dream_session(session_id: str):
    return {"message": f"Get dream session {session_id} — stub"}


@router.get("/{session_id}/proposals")
async def list_dream_proposals(session_id: str):
    return {"message": f"List proposals for session {session_id} — stub"}
