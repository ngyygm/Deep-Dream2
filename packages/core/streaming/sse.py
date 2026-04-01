"""SSE event types and helpers for streaming responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

import structlog

logger = structlog.get_logger()


class SSEEventType(str, Enum):
    # dream-code lifecycle
    INTENT_CLASSIFIED = "intent_classified"
    PLAN_GENERATED = "plan_generated"
    TOOL_CALL_STARTED = "tool_call_started"
    TOOL_CALL_RESULT = "tool_call_result"
    THOUGHT = "thought"
    PATCH_PROPOSED = "patch_proposed"
    ANSWER_CHUNK = "answer_chunk"
    DONE = "done"
    ERROR = "error"

    # Job progress
    JOB_CREATED = "job_created"
    JOB_STEP_UPDATE = "job_step_update"
    JOB_PROGRESS = "job_progress"
    JOB_COMPLETED = "job_completed"
    JOB_FAILED = "job_failed"


@dataclass
class SSEEvent:
    event: str
    data: dict[str, Any]
    id: Optional[str] = None

    def encode(self) -> str:
        """Encode as SSE text/event-stream format."""
        import json

        lines = []
        if self.id:
            lines.append(f"id: {self.id}")
        lines.append(f"event: {self.event}")
        lines.append(f"data: {json.dumps(self.data, ensure_ascii=False, default=str)}")
        lines.append("")
        lines.append("")
        return "\n".join(lines)
