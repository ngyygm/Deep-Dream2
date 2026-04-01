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

    Args:
        arguments: {query, graph_space_id, top_k}
        graph_space_id: Target graph space
        cfg: App configuration

    Returns:
        {answer, results: [{id, name, content, score}], total}
    """
    query = arguments.get("query", "")
    top_k = arguments.get("top_k", 10)

    logger.info("memory_search", query=query[:80], top_k=top_k)

    # Phase 1: Stub — return mock response
    # Phase 4: Call real hybrid search
    return {
        "answer": f"搜索 '{query}' 的结果：当前系统尚未接入搜索引擎 (Phase 4 将实现)",
        "results": [],
        "total": 0,
    }
