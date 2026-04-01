"""Concepts (entity) endpoints (stub)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v2/concepts", tags=["concepts"])


@router.get("")
async def list_concepts():
    return {"message": "List concepts — stub"}


@router.get("/{concept_id}")
async def get_concept(concept_id: str):
    return {"message": f"Get concept {concept_id} — stub"}


@router.get("/{concept_id}/versions")
async def list_concept_versions(concept_id: str):
    return {"message": f"List versions for concept {concept_id} — stub"}
