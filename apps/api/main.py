"""Deep-Dream2 FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from packages.config import get_config
from packages.storage.postgres.connection import get_pool, close_pool

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    cfg = get_config()
    logger.info("startup", version="0.1.0")

    # Init DB pool
    pool = await get_pool()
    app.state.db_pool = pool

    # Init dream-code engine
    from packages.dream_code.engine import DreamCodeEngine
    app.state.dream_code_engine = DreamCodeEngine(cfg)

    logger.info("startup.complete")
    yield

    # Shutdown
    await close_pool()
    logger.info("shutdown.complete")


def create_app() -> FastAPI:
    cfg = get_config()

    app = FastAPI(
        title="Deep-Dream2",
        description="dream-code powered long-term memory service",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS
    origins = cfg.get("server", {}).get("cors_origins", [])
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Custom middleware
    from apps.api.middleware.graph_space_ctx import GraphSpaceContextMiddleware
    from apps.api.middleware.logging import LoggingMiddleware
    app.add_middleware(GraphSpaceContextMiddleware)
    app.add_middleware(LoggingMiddleware)

    # Routers
    from apps.api.routers import (
        health,
        graph_spaces,
        dream_code,
        episodes,
        search,
        subgraph,
        concepts,
        relations,
        patches,
        dream,
        jobs,
        observability,
    )

    app.include_router(health.router)
    app.include_router(graph_spaces.router)
    app.include_router(dream_code.router)
    app.include_router(episodes.router)
    app.include_router(search.router)
    app.include_router(subgraph.router)
    app.include_router(concepts.router)
    app.include_router(relations.router)
    app.include_router(patches.router)
    app.include_router(dream.router)
    app.include_router(jobs.router)
    app.include_router(observability.router)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    cfg = get_config()
    uvicorn.run(
        "apps.api.main:app",
        host=cfg["server"]["host"],
        port=cfg["server"]["port"],
        reload=True,
    )
