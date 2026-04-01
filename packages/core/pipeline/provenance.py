"""Provenance — LLM call recording for reproducibility."""

from __future__ import annotations

import hashlib
import time
from typing import Any
from uuid import UUID

import asyncpg
import structlog

logger = structlog.get_logger()


async def record_llm_call(
    pool: asyncpg.Pool,
    graph_space_id: UUID,
    model: str,
    provider: str,
    request_summary: str,
    response_text: str,
    *,
    job_id: UUID | None = None,
    dream_session_id: UUID | None = None,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: int = 0,
) -> UUID:
    """Record an LLM call for provenance and reproducibility."""
    from uuid import uuid4

    call_id = uuid4()
    response_hash = hashlib.sha256(response_text.encode()).hexdigest()[:16]

    async with pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO llm_calls
               (id, graph_space_id, job_id, dream_session_id, model, provider,
                prompt_tokens, completion_tokens, latency_ms,
                request_summary, response_hash)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)""",
            call_id, graph_space_id, job_id, dream_session_id,
            model, provider, prompt_tokens, completion_tokens, latency_ms,
            request_summary[:500], response_hash,
        )

    logger.debug(
        "provenance.recorded",
        call_id=str(call_id),
        model=model,
        latency_ms=latency_ms,
    )
    return call_id


class ProvenanceTracker:
    """Context manager for tracking LLM calls within a job."""

    def __init__(self, pool: asyncpg.Pool, graph_space_id: UUID, job_id: UUID | None = None):
        self.pool = pool
        self.graph_space_id = graph_space_id
        self.job_id = job_id
        self.calls: list[UUID] = []

    async def record(
        self,
        model: str,
        provider: str,
        request_summary: str,
        response_text: str,
        **kwargs,
    ) -> UUID:
        call_id = await record_llm_call(
            self.pool, self.graph_space_id, model, provider,
            request_summary, response_text,
            job_id=self.job_id, **kwargs,
        )
        self.calls.append(call_id)
        return call_id
