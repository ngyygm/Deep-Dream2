"""Entity alignment — Jaccard + embedding similarity + LLM adjudication."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import structlog

from packages.llm.client import LLMClient
from packages.llm.prompts import ANALYZE_ENTITY_CANDIDATES_SYSTEM_PROMPT

logger = structlog.get_logger()


@dataclass
class AlignmentResult:
    action: str  # "create_new" | "merge" | "update" | "create_relation"
    matched_family_id: Optional[str] = None
    confidence: float = 0.0
    reason: str = ""
    relation_content: str = ""


def jaccard_similarity(s1: str, s2: str) -> float:
    """Compute Jaccard similarity between two strings (character n-gram)."""
    if not s1 or not s2:
        return 0.0
    # Character bigrams
    bigrams1 = {s1[i:i+2] for i in range(len(s1) - 1)}
    bigrams2 = {s2[i:i+2] for i in range(len(s2) - 1)}
    if not bigrams1 or not bigrams2:
        return 0.0
    intersection = bigrams1 & bigrams2
    union = bigrams1 | bigrams2
    return len(intersection) / len(union)


async def align_entity(
    llm: LLMClient,
    entity_name: str,
    entity_content: str,
    candidates: list[dict],
    *,
    jaccard_threshold: float = 0.5,
    embedding_threshold: float = 0.7,
) -> AlignmentResult:
    """Align an extracted entity against existing candidates.

    Uses a multi-stage approach:
    1. Jaccard similarity for quick filtering
    2. LLM adjudication for final decision

    Args:
        llm: LLM client for adjudication
        entity_name: New entity name
        entity_content: New entity content
        candidates: List of {"family_id", "name", "content"} from DB

    Returns:
        AlignmentResult with action and optional matched_family_id
    """
    if not candidates:
        return AlignmentResult(action="create_new", confidence=1.0)

    # Stage 1: Jaccard filter
    scored = []
    for c in candidates:
        score = jaccard_similarity(entity_name.lower(), c["name"].lower())
        if score >= jaccard_threshold:
            scored.append((c, score))

    if not scored:
        return AlignmentResult(action="create_new", confidence=0.9)

    # Stage 2: Pick top candidates for LLM review
    scored.sort(key=lambda x: x[1], reverse=True)
    top = scored[:5]

    # Stage 3: LLM adjudication
    candidates_text = ""
    for c, score in top:
        candidates_text += f"\n### 候选: {c['name']} (ID: {c['family_id']}, 相似度: {score:.2f})\n{c['content']}\n"

    user_prompt = f"""## 新实体
名称: {entity_name}
描述: {entity_content}

## 候选实体
{candidates_text}

请判断新实体与候选实体的关系。"""

    try:
        response = await llm.chat(
            prompt=user_prompt,
            system_prompt=ANALYZE_ENTITY_CANDIDATES_SYSTEM_PROMPT,
        )
        import json
        result = json.loads(response)

        action = result.get("action", "no_action")
        if action == "merge":
            target = result.get("merge_target", "")
            # Find matching candidate
            for c, _ in top:
                if str(c["family_id"]) == target:
                    return AlignmentResult(
                        action="merge",
                        matched_family_id=target,
                        confidence=0.9,
                        reason=result.get("reason", ""),
                    )
            # Fallback: merge with top candidate
            return AlignmentResult(
                action="merge",
                matched_family_id=str(top[0][0]["family_id"]),
                confidence=0.8,
                reason=result.get("reason", ""),
            )
        elif action == "create_relation":
            return AlignmentResult(
                action="create_relation",
                confidence=0.8,
                reason=result.get("reason", ""),
                relation_content=result.get("relation_content", ""),
            )
        else:
            return AlignmentResult(action="create_new", confidence=0.8)

    except Exception as e:
        logger.warning("aligner.llm_failed", error=str(e))
        # Fallback: if Jaccard is very high, merge; otherwise create new
        if top[0][1] > 0.8:
            return AlignmentResult(
                action="merge",
                matched_family_id=str(top[0][0]["family_id"]),
                confidence=top[0][1],
            )
        return AlignmentResult(action="create_new", confidence=0.7)
