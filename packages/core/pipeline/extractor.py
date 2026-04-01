"""Entity and relation extractor — async LLM-based extraction."""

from __future__ import annotations

import json
import re
from typing import Any

import structlog

from packages.llm.client import LLMClient
from packages.llm.prompts import (
    EXTRACT_ENTITIES_AND_RELATIONS_SYSTEM_PROMPT,
    EXTRACT_ENTITIES_SINGLE_PASS_SYSTEM_PROMPT,
    EXTRACT_RELATIONS_SINGLE_PASS_SYSTEM_PROMPT,
)

logger = structlog.get_logger()

JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*\n?(.*?)\n?```", re.DOTALL)


def _parse_json_block(text: str) -> Any:
    """Extract and parse JSON from a markdown code block."""
    m = JSON_BLOCK_RE.search(text)
    payload = m.group(1).strip() if m else text.strip()
    return json.loads(payload)


async def extract_entities_and_relations(
    llm: LLMClient,
    text: str,
    memory_cache: str = "",
) -> dict[str, list[dict]]:
    """Extract entities and relations from text in a single LLM call.

    Returns: {"entities": [{"name": ..., "content": ...}], "relations": [...]}
    """
    user_parts = []
    if memory_cache:
        user_parts.append(f"## 记忆缓存\n{memory_cache}")
    user_parts.append(f"## 输入文本\n{text}")

    user_prompt = "\n\n".join(user_parts)

    response = await llm.chat(
        prompt=user_prompt,
        system_prompt=EXTRACT_ENTITIES_AND_RELATIONS_SYSTEM_PROMPT,
    )

    try:
        result = _parse_json_block(response)
        if isinstance(result, dict):
            return {
                "entities": result.get("entities", []),
                "relations": result.get("relations", []),
            }
        return {"entities": [], "relations": []}
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("extractor.parse_failed", error=str(e))
        return {"entities": [], "relations": []}


async def extract_entities(
    llm: LLMClient,
    text: str,
    memory_cache: str = "",
) -> list[dict]:
    """Extract entities only from text."""
    user_parts = []
    if memory_cache:
        user_parts.append(f"## 记忆缓存\n{memory_cache}")
    user_parts.append(f"## 输入文本\n{text}")
    user_parts.append("## 概念实体列表")

    response = await llm.chat(
        prompt="\n\n".join(user_parts),
        system_prompt=EXTRACT_ENTITIES_SINGLE_PASS_SYSTEM_PROMPT,
    )

    try:
        result = _parse_json_block(response)
        if isinstance(result, list):
            return result
        return []
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("extractor.entities_parse_failed", error=str(e))
        return []


async def extract_relations(
    llm: LLMClient,
    text: str,
    entity_names: list[str],
    memory_cache: str = "",
) -> list[dict]:
    """Extract relations between given entities from text."""
    entity_list = "\n".join(f"- {name}" for name in entity_names)

    user_parts = []
    if memory_cache:
        user_parts.append(f"## 记忆缓存\n{memory_cache}")
    user_parts.append(f"## 概念实体列表\n{entity_list}")
    user_parts.append(f"## 输入文本\n{text}")

    response = await llm.chat(
        prompt="\n\n".join(user_parts),
        system_prompt=EXTRACT_RELATIONS_SINGLE_PASS_SYSTEM_PROMPT,
    )

    try:
        result = _parse_json_block(response)
        if isinstance(result, list):
            return result
        return []
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("extractor.relations_parse_failed", error=str(e))
        return []
