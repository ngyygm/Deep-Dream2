"""Patch endpoints — list, approve, apply."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import asyncpg
import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from apps.api.deps import get_db, require_graph_space_id
from packages.core.scheduler.job_queue import enqueue

logger = structlog.get_logger()
router = APIRouter(prefix="/v2/patches", tags=["patches"])


@router.get("")
async def list_patches(
    graph_space_id: UUID = Depends(require_graph_space_id),
    status: str | None = None,
    limit: int = 50,
    db: asyncpg.Connection = Depends(get_db),
):
    """List patches for a graph space."""
    if status:
        rows = await db.fetch(
            """SELECT p.*,
                (SELECT json_agg(json_build_object(
                    'id', pi.id, 'seq_no', pi.seq_no, 'action', pi.action,
                    'target_family_id', pi.target_family_id,
                    'payload', pi.payload, 'diff_summary', pi.diff_summary,
                    'reasoning', pi.reasoning
                ) ORDER BY pi.seq_no)
                FROM patch_items pi WHERE pi.patch_id = p.id) as items
               FROM patches p
               WHERE p.graph_space_id = $1 AND p.status = $2
               ORDER BY p.created_at DESC LIMIT $3""",
            graph_space_id, status, limit,
        )
    else:
        rows = await db.fetch(
            """SELECT p.*,
                (SELECT json_agg(json_build_object(
                    'id', pi.id, 'seq_no', pi.seq_no, 'action', pi.action,
                    'target_family_id', pi.target_family_id,
                    'payload', pi.payload, 'diff_summary', pi.diff_summary,
                    'reasoning', pi.reasoning
                ) ORDER BY pi.seq_no)
                FROM patch_items pi WHERE pi.patch_id = p.id) as items
               FROM patches p
               WHERE p.graph_space_id = $1
               ORDER BY p.created_at DESC LIMIT $2""",
            graph_space_id, limit,
        )
    return [dict(r) for r in rows]


@router.get("/{patch_id}")
async def get_patch(
    patch_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """Get patch with items."""
    row = await db.fetchrow(
        """SELECT p.*,
            (SELECT json_agg(json_build_object(
                'id', pi.id, 'seq_no', pi.seq_no, 'action', pi.action,
                'target_family_id', pi.target_family_id,
                'payload', pi.payload, 'diff_summary', pi.diff_summary,
                'reasoning', pi.reasoning
            ) ORDER BY pi.seq_no)
            FROM patch_items pi WHERE pi.patch_id = p.id) as items
           FROM patches p WHERE p.id = $1""",
        patch_id,
    )
    if not row:
        raise HTTPException(404, "Patch not found")
    return dict(row)


@router.post("/{patch_id}:approve")
async def approve_patch(
    patch_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """Approve a pending patch and queue it for application."""
    row = await db.fetchrow("SELECT * FROM patches WHERE id = $1", patch_id)
    if not row:
        raise HTTPException(404, "Patch not found")
    if row["status"] != "pending":
        raise HTTPException(400, f"Patch status is {row['status']}, expected pending")

    await db.execute(
        "UPDATE patches SET status = 'approved' WHERE id = $1",
        patch_id,
    )

    # Queue apply_patch job
    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()
    job_id = await enqueue(
        pool,
        row["graph_space_id"],
        "apply_patch",
        patch_id=patch_id,
    )

    logger.info("patches.approved", patch_id=str(patch_id), job_id=str(job_id))
    return {"patch_id": str(patch_id), "status": "approved", "job_id": str(job_id)}


@router.post("/{patch_id}:reject")
async def reject_patch(
    patch_id: UUID,
    db: asyncpg.Connection = Depends(get_db),
):
    """Reject a pending patch."""
    result = await db.execute(
        "UPDATE patches SET status = 'rejected' WHERE id = $1 AND status = 'pending'",
        patch_id,
    )
    if result == "UPDATE 0":
        raise HTTPException(404, "Patch not found or not pending")
    return {"patch_id": str(patch_id), "status": "rejected"}
