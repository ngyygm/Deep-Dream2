"""Patch endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/patches", tags=["patches"])


@router.get("")
async def list_patches():
    return {"message": "List patches — stub"}


@router.post("/{patch_id}:approve")
async def approve_patch(patch_id: str):
    return {"message": f"Approve patch {patch_id} — stub"}


@router.post("/{patch_id}:apply")
async def apply_patch(patch_id: str):
    return {"message": f"Apply patch {patch_id} — stub"}
