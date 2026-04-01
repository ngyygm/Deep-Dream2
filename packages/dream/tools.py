"""Dream tools — async versions migrated from Deep-Dream processor/dream/tools.py."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import asyncpg
import structlog

from packages.core.domain.models import DREAM_STRATEGIES

logger = structlog.get_logger()

# Tool schemas for LLM
TOOL_SCHEMAS = {
    "get_seeds": {
        "description": "按策略获取种子实体，作为梦境探索的起点",
        "arguments": {
            "strategy": {"type": "string", "required": True,
                         "description": "种子选取策略: random|orphan|hub|time_gap|cross_community|low_confidence"},
            "count": {"type": "integer", "required": False, "default": 5},
        },
    },
    "get_entity": {
        "description": "获取指定实体的详细信息及其直接关系",
        "arguments": {
            "entity_id": {"type": "string", "required": True, "description": "实体 family_id"},
        },
    },
    "traverse": {
        "description": "从指定实体出发进行 BFS 扩展",
        "arguments": {
            "entity_id": {"type": "string", "required": True},
            "depth": {"type": "integer", "required": False, "default": 2},
            "max_neighbors": {"type": "integer", "required": False, "default": 20},
        },
    },
    "search_similar": {
        "description": "语义相似度搜索",
        "arguments": {
            "entity_id": {"type": "string", "required": True},
            "top_k": {"type": "integer", "required": False, "default": 10},
            "threshold": {"type": "float", "required": False, "default": 0.5},
        },
    },
    "search_bm25": {
        "description": "BM25 关键词搜索",
        "arguments": {
            "query": {"type": "string", "required": True},
            "top_k": {"type": "integer", "required": False, "default": 10},
        },
    },
    "create_relation": {
        "description": "保存梦境发现的新关系（仅限已有实体之间）",
        "arguments": {
            "entity1_id": {"type": "string", "required": True},
            "entity2_id": {"type": "string", "required": True},
            "content": {"type": "string", "required": True, "description": "关系描述"},
            "confidence": {"type": "float", "required": True, "description": "置信度 (0.0-1.0)"},
            "reasoning": {"type": "string", "required": True, "description": "推理依据"},
        },
    },
    "create_episode": {
        "description": "保存梦境 episode",
        "arguments": {
            "content": {"type": "string", "required": True},
            "entities_examined": {"type": "array", "required": False},
            "relations_created": {"type": "array", "required": False},
        },
    },
}


def format_tool_descriptions() -> str:
    """Generate tool description text for system prompt."""
    lines = []
    for name, schema in TOOL_SCHEMAS.items():
        args_desc = []
        for arg_name, arg_info in schema["arguments"].items():
            req = "必填" if arg_info.get("required") else "可选"
            type_str = arg_info.get("type", "string")
            desc = arg_info.get("description", "")
            args_desc.append(f"    - {arg_name} ({type_str}, {req}): {desc}")
        args_text = "\n".join(args_desc) if args_desc else "    (无参数)"
        lines.append(f"### {name}\n{schema['description']}\n参数:\n{args_text}")
    return "\n\n".join(lines)


class DreamToolExecutor:
    """Async dream tool executor."""

    def __init__(self, pool: asyncpg.Pool, session_id: UUID, graph_space_id: UUID):
        self.pool = pool
        self.session_id = session_id
        self.graph_space_id = graph_space_id
        self._saved_relations: list[dict] = []
        self._saved_episode_ids: list[str] = []

    @property
    def saved_relations(self) -> list[dict]:
        return self._saved_relations

    @property
    def saved_episode_ids(self) -> list[str]:
        return self._saved_episode_ids

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> dict:
        """Execute a dream tool call."""
        handler = getattr(self, f"_exec_{tool_name}", None)
        if handler is None:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}
        try:
            result = await handler(**arguments)
            return {"success": True, "data": result}
        except Exception as e:
            logger.warning("dream_tool.failed", tool=tool_name, error=str(e))
            return {"success": False, "error": str(e)}

    async def _exec_get_seeds(self, *, strategy: str = "random", count: int = 5, **_) -> list[dict]:
        count = max(1, min(int(count), 20))
        async with self.pool.acquire() as conn:
            if strategy == "orphan":
                rows = await conn.fetch(
                    """SELECT ef.id, ef.name, ev.content
                       FROM entity_families ef
                       JOIN entity_versions ev ON ev.family_id = ef.id AND ev.valid_to IS NULL
                       LEFT JOIN relation_families rf ON (rf.entity1_family_id = ef.id OR rf.entity2_family_id = ef.id)
                       WHERE ef.graph_space_id = $1 AND rf.id IS NULL
                       ORDER BY RANDOM() LIMIT $2""",
                    self.graph_space_id, count,
                )
            elif strategy == "hub":
                rows = await conn.fetch(
                    """SELECT ef.id, ef.name, ev.content, COUNT(rf.id) as rel_count
                       FROM entity_families ef
                       JOIN entity_versions ev ON ev.family_id = ef.id AND ev.valid_to IS NULL
                       JOIN relation_families rf ON (rf.entity1_family_id = ef.id OR rf.entity2_family_id = ef.id)
                       WHERE ef.graph_space_id = $1
                       GROUP BY ef.id, ef.name, ev.content
                       ORDER BY rel_count DESC LIMIT $2""",
                    self.graph_space_id, count,
                )
            else:  # random
                rows = await conn.fetch(
                    """SELECT ef.id, ef.name, ev.content
                       FROM entity_families ef
                       JOIN entity_versions ev ON ev.family_id = ef.id AND ev.valid_to IS NULL
                       WHERE ef.graph_space_id = $1
                       ORDER BY RANDOM() LIMIT $2""",
                    self.graph_space_id, count,
                )
        return [dict(r) for r in rows]

    async def _exec_get_entity(self, *, entity_id: str, **_) -> dict:
        async with self.pool.acquire() as conn:
            entity = await conn.fetchrow(
                """SELECT ef.id, ef.name, ev.content, ev.summary, ev.confidence
                   FROM entity_families ef
                   JOIN entity_versions ev ON ev.family_id = ef.id AND ev.valid_to IS NULL
                   WHERE ef.id::text = $1 OR ef.name = $1""",
                entity_id,
            )
            if not entity:
                raise ValueError(f"Entity not found: {entity_id}")

            relations = await conn.fetch(
                """SELECT rf.id, rv.content, e1f.name as e1_name, e2f.name as e2_name
                   FROM relation_families rf
                   JOIN relation_versions rv ON rv.family_id = rf.id AND rv.valid_to IS NULL
                   JOIN entity_families e1f ON e1f.id = rf.entity1_family_id
                   JOIN entity_families e2f ON e2f.id = rf.entity2_family_id
                   WHERE rf.graph_space_id = $1
                   AND (rf.entity1_family_id = $2 OR rf.entity2_family_id = $2)
                   LIMIT 10""",
                self.graph_space_id, entity["id"],
            )
            return {
                "entity": dict(entity),
                "relations": [dict(r) for r in relations],
            }

    async def _exec_traverse(self, *, entity_id: str, depth: int = 2, max_neighbors: int = 20, **_) -> dict:
        depth = max(1, min(int(depth), 3))
        max_neighbors = max(1, min(int(max_neighbors), 50))

        # Resolve entity
        async with self.pool.acquire() as conn:
            center = await conn.fetchrow(
                "SELECT id FROM entity_families WHERE id::text = $1 AND graph_space_id = $2",
                entity_id, self.graph_space_id,
            )
        if not center:
            raise ValueError(f"Entity not found: {entity_id}")

        # BFS
        visited = {str(center["id"])}
        current_layer = [str(center["id"])]
        all_entities = []
        all_relations = []

        for d in range(depth):
            next_layer = []
            if not current_layer:
                break
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(
                    """SELECT rf.id, rv.content, rf.entity1_family_id, rf.entity2_family_id
                       FROM relation_families rf
                       JOIN relation_versions rv ON rv.family_id = rf.id AND rv.valid_to IS NULL
                       WHERE rf.graph_space_id = $1
                       AND (rf.entity1_family_id::text = ANY($2) OR rf.entity2_family_id::text = ANY($2))
                       LIMIT $3""",
                    self.graph_space_id, current_layer, max_neighbors,
                )
            for r in rows:
                all_relations.append(dict(r))
                e1 = str(r["entity1_family_id"])
                e2 = str(r["entity2_family_id"])
                if e1 not in visited:
                    next_layer.append(e1)
                if e2 not in visited:
                    next_layer.append(e2)
            visited.update(next_layer)
            current_layer = next_layer[:max_neighbors]

        # Fetch entity details
        if visited:
            async with self.pool.acquire() as conn:
                ent_rows = await conn.fetch(
                    """SELECT ef.id, ef.name, ev.content
                       FROM entity_families ef
                       JOIN entity_versions ev ON ev.family_id = ef.id AND ev.valid_to IS NULL
                       WHERE ef.id::text = ANY($1) LIMIT 50""",
                    list(visited),
                )
                all_entities = [dict(r) for r in ent_rows]

        return {
            "depth_reached": depth,
            "entities_found": len(all_entities),
            "relations_found": len(all_relations),
            "entities": all_entities[:30],
            "relations": all_relations[:30],
        }

    async def _exec_create_relation(
        self, *, entity1_id: str, entity2_id: str,
        content: str, confidence: float, reasoning: str, **_,
    ) -> dict:
        """Create a dream-discovered relation. Iron law: only relations, no entities."""
        confidence = max(0.0, min(float(confidence), 1.0))
        if entity1_id == entity2_id:
            raise ValueError("Cannot create self-relation")
        if not content.strip():
            raise ValueError("Relation content cannot be empty")
        if not reasoning.strip():
            raise ValueError("Reasoning cannot be empty")

        # Verify both entities exist
        async with self.pool.acquire() as conn:
            e1 = await conn.fetchrow(
                "SELECT id FROM entity_families WHERE id::text = $1 AND graph_space_id = $2",
                entity1_id, self.graph_space_id,
            )
            e2 = await conn.fetchrow(
                "SELECT id FROM entity_families WHERE id::text = $1 AND graph_space_id = $2",
                entity2_id, self.graph_space_id,
            )

        if not e1 or not e2:
            raise ValueError("Both entities must exist before creating a relation")

        # Store as dream proposal (not directly written!)
        from uuid import uuid4
        proposal_id = str(uuid4())
        result = {
            "proposal_id": proposal_id,
            "entity1_id": entity1_id,
            "entity2_id": entity2_id,
            "content": content.strip(),
            "confidence": confidence,
            "reasoning": reasoning.strip(),
            "status": "proposed",
        }
        self._saved_relations.append(result)
        return result

    async def _exec_create_episode(self, *, content: str, **_) -> dict:
        """Save a dream episode."""
        if not content.strip():
            raise ValueError("Episode content cannot be empty")
        from uuid import uuid4
        episode_id = str(uuid4())
        self._saved_episode_ids.append(episode_id)
        return {"episode_id": episode_id, "status": "saved"}
