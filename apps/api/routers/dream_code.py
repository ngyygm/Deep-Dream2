"""dream-code unified intent endpoint — SSE streaming."""

from __future__ import annotations

import json
from uuid import UUID, uuid4
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from apps.api.deps import get_db, require_graph_space_id
from packages.core.streaming.sse import SSEEvent, SSEEventType
from packages.dream_code.engine import DreamCodeEngine

logger = structlog.get_logger()
router = APIRouter(tags=["dream-code"])


class DreamCodeRequest(BaseModel):
    intent: str
    graph_space_id: Optional[UUID] = None
    conversation_id: Optional[UUID] = None
    context: dict = {}


@router.post("/v2/dream-code")
async def dream_code(
    body: DreamCodeRequest,
    request: Request,
    graph_space_id: UUID = Depends(require_graph_space_id),
):
    """Unified dream-code endpoint — returns SSE stream."""
    engine: DreamCodeEngine = request.app.state.dream_code_engine

    async def event_generator():
        try:
            async for event in engine.handle_intent(
                intent=body.intent,
                graph_space_id=graph_space_id,
                conversation_id=body.conversation_id,
                context=body.context,
            ):
                yield event.encode()
        except Exception as e:
            logger.error("dream_code.error", error=str(e))
            error_event = SSEEvent(
                event=SSEEventType.ERROR,
                data={"error": str(e)},
            )
            yield error_event.encode()

    return EventSourceResponse(event_generator())
