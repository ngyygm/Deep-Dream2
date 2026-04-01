"""patch_review tool — display and review patches and dream proposals."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog

logger = structlog.get_logger()


async def patch_review(
    arguments: dict[str, Any],
    graph_space_id: UUID,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Review pending patches or dream proposals.

    Actions:
    - list: List pending patches
    - show: Show a specific patch with items
    - consolidate: Propose consolidation patches
    """
    action = arguments.get("action", "list")
    patch_id = arguments.get("patch_id")

    logger.info("patch_review", action=action, patch_id=patch_id)

    try:
        from packages.storage.postgres.connection import get_pool
        pool = await get_pool()

        if action == "show" and patch_id:
            return await _show_patch(pool, patch_id)
        elif action == "list":
            return await _list_patches(pool, graph_space_id)
        elif action == "proposals":
            session_id = arguments.get("session_id")
            return await _list_proposals(pool, session_id)
        else:
            return await _list_patches(pool, graph_space_id)

    except Exception as e:
        logger.warning("patch_review.error", error=str(e))
        return {"patches": [], "total": 0, "message": f"Error: {str(e)}"}


async def _list_patches(pool, graph_space_id: UUID) -> dict:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """SELECT p.id, p.status, p.created_at, p.applied_at,
                      (SELECT count(*) FROM patch_items pi WHERE pi.patch_id = p.id) as item_count
               FROM patches p
               WHERE p.graph_space_id = $1
               ORDER BY p.created_at DESC LIMIT 20""",
            graph_space_id,
        )
    patches = []
    for r in rows:
        patches.append({
            "id": str(r["id"]),
            "status": r["status"],
            "item_count": r["item_count"],
            "created_at": str(r["created_at"]),
        })

    answer = f"共 {len(patches)} 个补丁" if patches else "暂无补丁"
    for p in patches[:5]:
        answer += f"\n- [{p['status']}] {p['id'][:8]}... ({p['item_count']} 项)"

    return {"answer": answer, "patches": patches, "total": len(patches)}


async def _show_patch(pool, patch_id: str) -> dict:
    from uuid import UUID as U
    async with pool.acquire() as conn:
        patch = await conn.fetchrow(
            "SELECT * FROM patches WHERE id = $1", U(patch_id),
        )
        if not patch:
            return {"answer": f"补丁 {patch_id} 不存在", "patch": None}

        items = await conn.fetch(
            "SELECT * FROM patch_items WHERE patch_id = $1 ORDER BY seq_no",
            U(patch_id),
        )

    answer = f"补丁 {patch_id[:8]}... 状态: {patch['status']}\n"
    for item in items:
        answer += f"\n- [{item['action']}] {item.get('diff_summary', '')}"

    return {
        "answer": answer,
        "patch": dict(patch),
        "items": [dict(i) for i in items],
    }


async def _list_proposals(pool, session_id: str | None) -> dict:
    if not session_id:
        return {"answer": "请提供 session_id", "proposals": []}

    from uuid import UUID as U
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT * FROM dream_proposals WHERE session_id = $1 ORDER BY created_at",
            U(session_id),
        )

    proposals = [dict(r) for r in rows]
    answer = f"Dream 会话 {session_id[:8]}... 共 {len(proposals)} 个提案"
    for p in proposals[:5]:
        answer += f"\n- [{p['strategy']}] 置信度: {p['confidence']:.2f}"

    return {"answer": answer, "proposals": proposals, "total": len(proposals)}
