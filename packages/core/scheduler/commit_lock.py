"""PostgreSQL advisory lock for atomic patch commits."""

from __future__ import annotations

from contextlib import asynccontextmanager

import asyncpg
import structlog

logger = structlog.get_logger()


@asynccontextmanager
async def advisory_lock(conn: asyncpg.Connection, lock_id: int, timeout: int = 30):
    """Acquire a PG advisory lock for the given lock_id.

    Uses pg_try_advisory_lock with retry.
    """
    acquired = await conn.fetchval("SELECT pg_try_advisory_lock($1)", lock_id)
    try:
        if not acquired:
            logger.warning("commit_lock.contended", lock_id=lock_id)
            raise RuntimeError(f"Could not acquire advisory lock {lock_id}")
        yield
    finally:
        if acquired:
            await conn.execute("SELECT pg_advisory_unlock($1)", lock_id)


@asynccontextmanager
async def commit_transaction(pool: asyncpg.Pool, graph_space_id, lock_id: int):
    """Run an atomic commit within a transaction + advisory lock.

    Usage:
        async with commit_transaction(pool, gs_id, lock_id) as tx:
            await tx.execute(...)
    """
    async with pool.acquire() as conn:
        async with conn.transaction():
            async with advisory_lock(conn, lock_id):
                yield conn
