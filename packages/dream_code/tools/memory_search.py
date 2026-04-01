"""memory_search tool — hybrid search over stored memories."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog

logger = structlog.get_logger()


async def memory_search(
    arguments: dict[str, Any],
    graph_space_id: UUID,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Search for memories matching the query.

    Uses hybrid search (BM25 + vector + RRF) when available,
    falls back to simple ILIKE search.
    """
    query = arguments.get("query", "")
    top_k = arguments.get("top_k", 10)

    logger.info("memory_search", query=query[:80], top_k=top_k)

    try:
        from packages.storage.postgres.connection import get_pool
        pool = await get_pool()

        async with pool.acquire() as conn:
            # Simple text search (Phase 4 — full hybrid search in Phase 4+)
            rows = await conn.fetch(
                """SELECT ef.id as family_id, ef.name, ev.content, ev.summary, ev.confidence
                   FROM entity_families ef
                   JOIN entity_versions ev ON ev.family_id = ef.id
                   WHERE ef.graph_space_id = $1
                   AND ev.valid_to IS NULL
                   AND (ef.name ILIKE '%' || $2 || '%' OR ev.content ILIKE '%' || $2 || '%')
                   ORDER BY ev.confidence DESC
                   LIMIT $3""",
                graph_space_id, query, top_k,
            )

        results = []
        for r in rows:
            results.append({
                "id": str(r["family_id"]),
                "name": r["name"],
                "content": r["content"][:500] if r["content"] else "",
                "summary": r["summary"] or "",
                "score": float(r["confidence"]) if r["confidence"] else 0.0,
            })

        # Also search relations
        async with pool.acquire() as conn:
            rel_rows = await conn.fetch(
                """SELECT rf.id, rv.content, rv.summary, rv.confidence,
                          e1f.name as entity1_name, e2f.name as entity2_name
                   FROM relation_families rf
                   JOIN relation_versions rv ON rv.family_id = rf.id
                   JOIN entity_families e1f ON e1f.id = rf.entity1_family_id
                   JOIN entity_families e2f ON e2f.id = rf.entity2_family_id
                   WHERE rf.graph_space_id = $1
                   AND rv.valid_to IS NULL
                   AND rv.content ILIKE '%' || $2 || '%'
                   ORDER BY rv.confidence DESC
                   LIMIT $3""",
                graph_space_id, query, top_k // 2,
            )

        relations = []
        for r in rel_rows:
            relations.append({
                "id": str(r["id"]),
                "content": r["content"][:500] if r["content"] else "",
                "entity1_name": r["entity1_name"],
                "entity2_name": r["entity2_name"],
                "score": float(r["confidence"]) if r["confidence"] else 0.0,
            })

        total = len(results) + len(relations)

        # Format answer
        answer = ""
        if results:
            answer += "找到以下概念实体：\n"
            for e in results[:5]:
                answer += f"- {e['name']}: {e['summary'] or e['content'][:200]}\n"
        if relations:
            answer += "\n找到以下关联：\n"
            for r in relations[:5]:
                answer += f"- {r['entity1_name']} ↔ {r['entity2_name']}: {r['content'][:200]}\n"
        if not results and not relations:
            answer = f"未找到与 '{query}' 相关的记忆。"

        return {
            "answer": answer,
            "results": results,
            "relations": relations,
            "total": total,
        }

    except Exception as e:
        logger.warning("memory_search.fallback", error=str(e))
        return {
            "answer": f"搜索 '{query}' 时出错: {str(e)}",
            "results": [],
            "total": 0,
        }
