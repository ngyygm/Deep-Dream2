"""Dream engine — strategy-based dream cycle orchestration."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Callable
from uuid import UUID, uuid4

import asyncpg
import structlog

from packages.core.domain.models import DREAM_STRATEGIES, DreamProposal
from packages.core.streaming.sse import SSEEvent, SSEEventType
from packages.dream.tools import DreamToolExecutor, format_tool_descriptions

logger = structlog.get_logger()

DREAM_SYSTEM_PROMPT = f"""你是一个自主梦境代理。你的任务是在知识图谱中发现新的、有意义的连接。

## 铁律
1. **只建关系不建实体**：你不能创建新实体，只能在已有实体之间发现关系
2. **必须有 reasoning**：每个关系必须有推理依据
3. **先检查再创建**：先检查两个实体之间是否已有关系
4. **所有发现走提案**：创建的关系只是提案，需要审批后才会生效

## 策略说明
{chr(10).join(f"- {k}: {v}" for k, v in DREAM_STRATEGIES.items())}

## 可用工具
{format_tool_descriptions()}

## 工作流程
1. 使用 get_seeds 获取种子实体
2. 使用 get_entity / traverse 深入了解实体
3. 使用 search_similar / search_bm25 寻找潜在关联
4. 使用 create_relation 提出新的关系发现
5. 使用 create_episode 记录本轮梦境

## 输出格式
使用 JSON 格式调用工具：
{{"tool": "tool_name", "arguments": {{...}}}}
"""


class DreamEngine:
    """Dream session engine — orchestrates strategy-based dream cycles."""

    def __init__(self, pool: asyncpg.Pool, cfg: dict[str, Any]):
        self.pool = pool
        self.cfg = cfg

    async def run_session(
        self,
        session_id: UUID,
        graph_space_id: UUID,
        strategies: list[str] | None = None,
        max_cycles: int = 5,
        max_tool_calls: int = 15,
        strategy_mode: str = "round_robin",
        event_callback: Callable[[SSEEvent], Any] | None = None,
    ) -> AsyncIterator[SSEEvent]:
        """Run a full dream session, yielding SSE events."""
        strategies = strategies or list(DREAM_STRATEGIES.keys())
        executor = DreamToolExecutor(self.pool, session_id, graph_space_id)

        from packages.llm.client import LLMClient
        llm = LLMClient(self.cfg)

        for cycle in range(max_cycles):
            strategy = self._select_strategy(strategies, cycle, strategy_mode)

            yield SSEEvent(
                event=SSEEventType.THOUGHT,
                data={"cycle": cycle, "strategy": strategy, "status": "starting"},
            )

            # Get seeds
            seeds_result = await executor.execute("get_seeds", {
                "strategy": self._map_strategy(strategy),
                "count": 5,
            })

            if not seeds_result["success"] or not seeds_result.get("data"):
                yield SSEEvent(
                    event=SSEEventType.THOUGHT,
                    data={"cycle": cycle, "strategy": strategy, "status": "no_seeds"},
                )
                continue

            seeds = seeds_result["data"]
            seed_names = [s.get("name", "") for s in seeds]

            yield SSEEvent(
                event=SSEEventType.THOUGHT,
                data={
                    "cycle": cycle, "strategy": strategy,
                    "seeds": seed_names,
                    "status": "seeds_selected",
                },
            )

            # LLM-driven exploration cycle
            conversation = [
                {"role": "system", "content": DREAM_SYSTEM_PROMPT},
                {"role": "user", "content": f"开始第 {cycle+1} 轮梦境探索。策略: {strategy}。\n种子实体: {json.dumps(seed_names, ensure_ascii=False)}\n请开始探索。"},
            ]

            for tool_call_idx in range(max_tool_calls):
                try:
                    response = await llm.client.chat.completions.create(
                        model=llm.model,
                        messages=conversation,
                        max_tokens=llm.max_tokens,
                        temperature=0.7,
                    )
                    assistant_text = response.choices[0].message.content or ""
                except Exception as e:
                    logger.warning("dream.llm_call_failed", error=str(e))
                    break

                # Try to parse tool call from response
                tool_call = self._parse_tool_call(assistant_text)
                if tool_call:
                    tool_name = tool_call.get("tool")
                    tool_args = tool_call.get("arguments", {})

                    yield SSEEvent(
                        event=SSEEventType.TOOL_CALL_STARTED,
                        data={"cycle": cycle, "tool": tool_name, "arguments": tool_args},
                    )

                    result = await executor.execute(tool_name, tool_args)

                    yield SSEEvent(
                        event=SSEEventType.TOOL_CALL_RESULT,
                        data={"cycle": cycle, "tool": tool_name, "result": result},
                    )

                    # Add to conversation
                    conversation.append({"role": "assistant", "content": assistant_text})
                    conversation.append({
                        "role": "user",
                        "content": f"工具 {tool_name} 执行结果:\n{json.dumps(result, ensure_ascii=False, default=str)}",
                    })
                else:
                    # No tool call — LLM is thinking or done
                    yield SSEEvent(
                        event=SSEEventType.THOUGHT,
                        data={"cycle": cycle, "thinking": assistant_text[:500]},
                    )
                    conversation.append({"role": "assistant", "content": assistant_text})
                    break

            # Update session progress
            async with self.pool.acquire() as conn:
                await conn.execute(
                    "UPDATE dream_sessions SET current_cycle = $2 WHERE id = $1",
                    session_id, cycle + 1,
                )

        # Save proposals
        proposals = []
        for rel in executor.saved_relations:
            proposal_id = uuid4()
            proposal = DreamProposal(
                id=proposal_id,
                session_id=session_id,
                strategy=rel.get("strategy", ""),
                reasoning=rel.get("reasoning", ""),
                evidence=[rel],
                confidence=rel.get("confidence", 0.0),
            )
            proposals.append(proposal)

            # Save to DB
            async with self.pool.acquire() as conn:
                await conn.execute(
                    """INSERT INTO dream_proposals (id, session_id, strategy, reasoning, evidence, confidence)
                       VALUES ($1, $2, $3, $4, $5, $6)""",
                    proposal_id, session_id, proposal.strategy,
                    proposal.reasoning,
                    json.dumps(proposal.evidence, default=str),
                    proposal.confidence,
                )

            yield SSEEvent(
                event=SSEEventType.PATCH_PROPOSED,
                data={"proposal_id": str(proposal_id), "relation": rel},
            )

        # Update session status
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE dream_sessions SET status = 'completed', completed_at = $2 WHERE id = $1",
                session_id, datetime.now(timezone.utc),
            )

        yield SSEEvent(
            event=SSEEventType.DONE,
            data={"session_id": str(session_id), "proposals": len(proposals)},
        )

    def _select_strategy(self, strategies: list[str], cycle: int, mode: str) -> str:
        if mode == "round_robin":
            return strategies[cycle % len(strategies)]
        elif mode == "random":
            import random
            return random.choice(strategies)
        return strategies[0]

    def _map_strategy(self, dream_strategy: str) -> str:
        """Map dream strategy to seed selection strategy."""
        mapping = {
            "free_association": "random",
            "contrastive": "random",
            "temporal_bridge": "time_gap",
            "cross_domain": "cross_community",
            "orphan_adoption": "orphan",
            "hub_remix": "hub",
            "leap": "random",
            "narrative": "random",
        }
        return mapping.get(dream_strategy, "random")

    def _parse_tool_call(self, text: str) -> dict | None:
        """Try to extract a tool call JSON from LLM response."""
        # Try direct JSON parse
        try:
            result = json.loads(text.strip())
            if isinstance(result, dict) and "tool" in result:
                return result
        except json.JSONDecodeError:
            pass

        # Try finding JSON in text
        import re
        json_match = re.search(r'\{[^{}]*"tool"[^{}]*\}', text, re.DOTALL)
        if json_match:
            try:
                result = json.loads(json_match.group())
                if "tool" in result:
                    return result
            except json.JSONDecodeError:
                pass

        # Try code block
        code_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
        if code_match:
            try:
                result = json.loads(code_match.group(1).strip())
                if isinstance(result, dict) and "tool" in result:
                    return result
            except json.JSONDecodeError:
                pass

        return None
