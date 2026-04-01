"""dream_trigger tool — start a dream consolidation session."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID, uuid4

import structlog

from packages.core.scheduler.job_queue import enqueue

logger = structlog.get_logger()


async def dream_trigger(
    arguments: dict[str, Any],
    graph_space_id: UUID,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Trigger a dream consolidation session.

    Creates a dream session record and queues a dream job.
    """
    strategies = arguments.get("strategies")
    max_cycles = arguments.get("max_cycles", 5)

    from packages.storage.postgres.connection import get_pool
    pool = await get_pool()

    session_id = uuid4()
    strategies = strategies or [
        "free_association", "cross_domain", "leap",
        "contrastive", "temporal_bridge",
    ]

    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO dream_sessions
               (id, graph_space_id, status, strategies, strategy_mode, max_cycles, max_tool_calls_per_cycle)
               VALUES ($1, $2, 'idle', $3, 'round_robin', $4, 15)""",
            session_id, graph_space_id,
            json.dumps(strategies), max_cycles,
        )

    job_id = await enqueue(
        pool, graph_space_id, "dream",
        dream_session_id=session_id,
        steps=["DREAM_CYCLE"],
        step_weights=[10.0],
    )

    logger.info("dream_trigger.queued", session_id=str(session_id), job_id=str(job_id))

    return {
        "session_id": str(session_id),
        "job_id": str(job_id),
        "status": "queued",
        "strategies": strategies,
        "max_cycles": max_cycles,
        "message": f"Dream session created with {len(strategies)} strategies, {max_cycles} cycles",
    }
