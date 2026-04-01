"""dream-code executor — runs tool call plans and streams SSE events."""

from __future__ import annotations

from typing import Any, AsyncIterator
from uuid import UUID

import structlog

from packages.core.streaming.sse import SSEEvent, SSEEventType
from packages.dream_code.planner import ToolCallPlan
from packages.dream_code.tools.memory_ingest import memory_ingest
from packages.dream_code.tools.memory_search import memory_search
from packages.dream_code.tools.dream_trigger import dream_trigger
from packages.dream_code.tools.patch_review import patch_review
from packages.dream_code.tools.entity_inspect import entity_inspect

logger = structlog.get_logger()

TOOL_REGISTRY = {
    "memory_ingest": memory_ingest,
    "memory_search": memory_search,
    "dream_trigger": dream_trigger,
    "patch_review": patch_review,
    "entity_inspect": entity_inspect,
}


class Executor:
    """Execute a ToolCallPlan, streaming SSE events for each step."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg

    async def execute(
        self,
        plan: ToolCallPlan,
        graph_space_id: UUID,
    ) -> AsyncIterator[SSEEvent]:
        """Execute all steps in the plan, respecting dependencies."""
        results: list[Any] = []

        for i, step in enumerate(plan.steps):
            # Wait for dependencies
            # (In Phase 1 all are sequential; Phase 2 adds parallel execution)

            tool_fn = TOOL_REGISTRY.get(step.tool)
            if not tool_fn:
                yield SSEEvent(
                    event=SSEEventType.ERROR,
                    data={"step": i, "tool": step.tool, "error": f"Unknown tool: {step.tool}"},
                )
                results.append(None)
                continue

            # Emit tool_call_started
            yield SSEEvent(
                event=SSEEventType.TOOL_CALL_STARTED,
                data={"step": i, "tool": step.tool, "arguments": step.arguments},
            )

            try:
                result = await tool_fn(step.arguments, graph_space_id, self.cfg)
                results.append(result)

                # Emit tool_call_result
                yield SSEEvent(
                    event=SSEEventType.TOOL_CALL_RESULT,
                    data={"step": i, "tool": step.tool, "result": result},
                )

                # If the tool produces answer chunks, emit them
                if isinstance(result, dict) and "answer" in result:
                    yield SSEEvent(
                        event=SSEEventType.ANSWER_CHUNK,
                        data={"text": result["answer"]},
                    )

            except Exception as e:
                logger.error("executor.tool_failed", step=i, tool=step.tool, error=str(e))
                yield SSEEvent(
                    event=SSEEventType.ERROR,
                    data={"step": i, "tool": step.tool, "error": str(e)},
                )
                results.append(None)
