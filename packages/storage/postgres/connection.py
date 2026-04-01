"""PostgreSQL async connection pool."""

from __future__ import annotations

import asyncpg
import structlog
from typing import Optional

from packages.config import get_config

logger = structlog.get_logger()

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        cfg = get_config()["database"]["postgres"]
        _pool = await asyncpg.create_pool(
            dsn=cfg["dsn"],
            min_size=cfg.get("pool_min", 2),
            max_size=cfg.get("pool_max", 10),
        )
        logger.info("postgres.pool_created")
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
        logger.info("postgres.pool_closed")
