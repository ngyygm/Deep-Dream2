"""Worker main — async job processor."""

from __future__ import annotations

import asyncio
import signal

import structlog

from packages.config import get_config
from packages.storage.postgres.connection import get_pool, close_pool

logger = structlog.get_logger()


async def main():
    cfg = get_config()
    logger.info("worker.starting")

    pool = await get_pool()

    # Import here to avoid circular imports
    from apps.worker.scheduler import Scheduler
    scheduler = Scheduler(pool, cfg)

    # Handle shutdown
    loop = asyncio.get_event_loop()
    stop = asyncio.Event()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    await scheduler.run(stop)

    await close_pool()
    logger.info("worker.stopped")


if __name__ == "__main__":
    asyncio.run(main())
