"""dream-code Engine — intent classification and orchestration.

This is the soul of Deep-Dream2. It receives free-form intent strings,
classifies them, plans a sequence of tool calls, and streams results back.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Optional
from uuid import UUID

import structlog

from packages.core.streaming.sse import SSEEvent, SSEEventType
from packages.dream_code.planner import Intent, ToolCallPlan, ToolCallStep
from packages.dream_code.executor import Executor

logger = structlog.get_logger()

INTENT_CLASSIFICATION_PROMPT = """你是一个意图分类器。分析用户的输入，判断其意图属于哪一类。

可选意图:
- INGEST: 用户想记录、记住、存储某些信息
- SEARCH: 用户想查询、搜索、了解某些信息
- DREAM: 用户想触发梦境巩固，整理记忆
- CONSOLIDATE: 用户想清理重复、合并相似内容
- INSPECT: 用户想查看某个实体的详情
- MULTI_STEP: 复杂请求，需要多个步骤

回复格式（严格JSON）:
{"intent": "INGEST", "confidence": 0.95, "reasoning": "用户说'记住这个'"}

用户输入: {intent}
"""


class DreamCodeEngine:
    """dream-code engine: intent → plan → execute → stream."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.executor = Executor(cfg)

    async def handle_intent(
        self,
        intent: str,
        graph_space_id: UUID,
        conversation_id: Optional[UUID] = None,
        context: Optional[dict] = None,
    ) -> AsyncIterator[SSEEvent]:
        """Main entry: classify intent → plan → execute → stream results."""
        ctx = context or {}

        # 1. Classify intent
        classified = await self._classify_intent(intent)
        yield SSEEvent(
            event=SSEEventType.INTENT_CLASSIFIED,
            data=classified,
        )

        intent_type = classified.get("intent", "SEARCH")
        logger.info("dream_code.intent_classified", intent=intent_type, text=intent[:80])

        # 2. Plan
        plan = self._build_plan(intent_type, intent, graph_space_id, ctx)
        yield SSEEvent(
            event=SSEEventType.PLAN_GENERATED,
            data={"steps": [s.model_dump() for s in plan.steps]},
        )

        # 3. Execute plan
        async for event in self.executor.execute(plan, graph_space_id):
            yield event

        # 4. Done
        yield SSEEvent(
            event=SSEEventType.DONE,
            data={"intent": intent_type},
        )

    async def _classify_intent(self, intent: str) -> dict:
        """Use LLM to classify the intent. Falls back to keyword matching."""
        # Try LLM classification
        try:
            from packages.llm.client import LLMClient
            llm = LLMClient(self.cfg)
            prompt = INTENT_CLASSIFICATION_PROMPT.format(intent=intent)
            response = await llm.chat(prompt)
            result = json.loads(response)
            return result
        except Exception as e:
            logger.warning("dream_code.llm_classify_failed", error=str(e))
            # Fallback: keyword matching
            return self._keyword_classify(intent)

    def _keyword_classify(self, intent: str) -> dict:
        """Simple keyword-based intent classification."""
        text = intent.lower()
        if any(kw in text for kw in ["记住", "记录", "保存", "存储", "remember", "save", "store", "记下"]):
            return {"intent": "INGEST", "confidence": 0.8, "reasoning": "keyword: remember/save"}
        if any(kw in text for kw in ["搜索", "查找", "查询", "知道", "了解", "search", "find", "query"]):
            return {"intent": "SEARCH", "confidence": 0.8, "reasoning": "keyword: search/query"}
        if any(kw in text for kw in ["梦境", "巩固", "整理", "dream", "consolidate"]):
            return {"intent": "DREAM", "confidence": 0.8, "reasoning": "keyword: dream"}
        if any(kw in text for kw in ["合并", "清理", "重复", "merge", "clean", "dedup"]):
            return {"intent": "CONSOLIDATE", "confidence": 0.8, "reasoning": "keyword: merge/clean"}
        if any(kw in text for kw in ["详情", "显示", "查看", "detail", "show", "inspect"]):
            return {"intent": "INSPECT", "confidence": 0.8, "reasoning": "keyword: inspect/detail"}
        # Default: SEARCH (most common)
        return {"intent": "SEARCH", "confidence": 0.5, "reasoning": "default fallback"}

    def _build_plan(
        self,
        intent_type: str,
        intent: str,
        graph_space_id: UUID,
        context: dict,
    ) -> ToolCallPlan:
        """Map intent type to a tool call plan."""
        from packages.dream_code.planner import ToolCallPlan, ToolCallStep

        steps = []

        if intent_type == "INGEST":
            steps.append(ToolCallStep(
                tool="memory_ingest",
                arguments={
                    "content": intent,
                    "graph_space_id": str(graph_space_id),
                    "source": context.get("source", "dream-code"),
                },
                depends_on=[],
            ))

        elif intent_type == "SEARCH":
            steps.append(ToolCallStep(
                tool="memory_search",
                arguments={
                    "query": intent,
                    "graph_space_id": str(graph_space_id),
                    "top_k": context.get("top_k", 10),
                },
                depends_on=[],
            ))

        elif intent_type == "DREAM":
            steps.append(ToolCallStep(
                tool="dream_trigger",
                arguments={
                    "graph_space_id": str(graph_space_id),
                    "strategies": context.get("strategies"),
                    "max_cycles": context.get("max_cycles", 5),
                },
                depends_on=[],
            ))

        elif intent_type == "CONSOLIDATE":
            steps.append(ToolCallStep(
                tool="memory_search",
                arguments={
                    "query": intent,
                    "graph_space_id": str(graph_space_id),
                    "top_k": 20,
                },
                depends_on=[],
            ))
            steps.append(ToolCallStep(
                tool="patch_review",
                arguments={
                    "graph_space_id": str(graph_space_id),
                    "action": "consolidate",
                },
                depends_on=[0],
            ))

        elif intent_type == "INSPECT":
            steps.append(ToolCallStep(
                tool="entity_inspect",
                arguments={
                    "query": intent,
                    "graph_space_id": str(graph_space_id),
                },
                depends_on=[],
            ))

        else:
            # MULTI_STEP or unknown — treat as SEARCH with follow-up
            steps.append(ToolCallStep(
                tool="memory_search",
                arguments={
                    "query": intent,
                    "graph_space_id": str(graph_space_id),
                },
                depends_on=[],
            ))

        return ToolCallPlan(steps=steps)
