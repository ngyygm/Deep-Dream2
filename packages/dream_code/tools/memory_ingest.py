"""memory_ingest tool — store content as an episode and queue ingest job."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

import structlog

logger = structlog.get_logger()


async def memory_ingest(
    arguments: dict[str, Any],
    graph_space_id: UUID,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Ingest content into the memory system.

    Args:
        arguments: {content, graph_space_id, source}
        graph_space_id: Target graph space
        cfg: App configuration

    Returns:
        {episode_id, job_id, status}
    """
    content = arguments.get("content", "")
    source = arguments.get("source", "dream-code")

    logger.info("memory_ingest", content_len=len(content), graph_space_id=str(graph_space_id))

    # Phase 1: Stub — return mock response
    # Phase 2: Create episode in DB, queue ingest job
    episode_id = str(uuid4())
    job_id = str(uuid4())

    return {
        "episode_id": episode_id,
        "job_id": job_id,
        "status": "queued",
        "message": f"Content queued for ingestion ({len(content)} chars)",
    }
