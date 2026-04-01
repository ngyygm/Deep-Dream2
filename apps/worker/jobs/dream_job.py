"""Dream job handler — run a dream consolidation session."""

from __future__ import annotations

import structlog

from packages.core.scheduler.job_queue import update_job_status, update_step

logger = structlog.get_logger()


async def run(pool, job: dict, cfg: dict):
    """Run a dream consolidation session."""
    job_id = job["id"]
    session_id = job.get("dream_session_id")
    graph_space_id = job["graph_space_id"]

    logger.info("dream_job.start", job_id=str(job_id), session_id=str(session_id))
    await update_job_status(pool, job_id, "running")
    await update_step(pool, job_id, "DREAM_CYCLE", "running")

    try:
        from packages.dream.engine import DreamEngine
        engine = DreamEngine(pool, cfg)

        # Get session config
        async with pool.acquire() as conn:
            session = await conn.fetchrow(
                "SELECT * FROM dream_sessions WHERE id = $1", session_id,
            )

        if not session:
            raise ValueError(f"Session {session_id} not found")

        strategies = session["strategies"]
        if isinstance(strategies, str):
            import json
            strategies = json.loads(strategies)

        # Update session status
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE dream_sessions SET status = 'running', started_at = now() WHERE id = $1",
                session_id,
            )

        # Run dream cycles
        proposal_count = 0
        async for event in engine.run_session(
            session_id=session_id,
            graph_space_id=graph_space_id,
            strategies=strategies,
            max_cycles=session["max_cycles"],
            max_tool_calls=session["max_tool_calls_per_cycle"],
            strategy_mode=session["strategy_mode"],
        ):
            # Count proposals
            if event.event == "patch_proposed":
                proposal_count += 1

            # Update progress
            progress = min(proposal_count / max(session["max_cycles"], 1), 1.0)
            await update_step(pool, job_id, "DREAM_CYCLE", "running", progress=progress)

        await update_step(pool, job_id, "DREAM_CYCLE", "completed", progress=1.0)
        await update_job_status(pool, job_id, "completed")

        logger.info("dream_job.done", job_id=str(job_id), proposals=proposal_count)

    except Exception as e:
        logger.error("dream_job.failed", job_id=str(job_id), error=str(e))
        await update_job_status(pool, job_id, "failed", error_message=str(e))
        # Also update session
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE dream_sessions SET status = 'failed' WHERE id = $1",
                session_id,
            )
