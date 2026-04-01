"""Patch planner — generates ordered PatchItem lists from alignment results."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

import structlog

from packages.core.domain.models import Patch, PatchItem, PatchItemAction

logger = structlog.get_logger()


class PatchPlan:
    """A plan of patches to apply."""

    def __init__(self, graph_space_id: UUID, episode_id: UUID | None = None):
        self.graph_space_id = graph_space_id
        self.episode_id = episode_id
        self.items: list[PatchItem] = []
        self._seq = 0

    def add_create_entity(self, name: str, content: str, **extra) -> UUID:
        item_id = uuid4()
        self.items.append(PatchItem(
            id=item_id,
            seq_no=self._seq,
            action=PatchItemAction.CREATE_ENTITY,
            payload={"name": name, "content": content, **extra},
        ))
        self._seq += 1
        return item_id

    def add_update_entity(self, family_id, new_content: str, reason: str = "", **extra) -> UUID:
        item_id = uuid4()
        target_uuid = UUID(str(family_id)) if not isinstance(family_id, UUID) else family_id
        self.items.append(PatchItem(
            id=item_id,
            seq_no=self._seq,
            action=PatchItemAction.UPDATE_ENTITY,
            target_family_id=target_uuid,
            payload={"content": new_content, **extra},
            reasoning=reason,
        ))
        self._seq += 1
        return item_id

    def add_create_relation(
        self,
        entity1_family_id,
        entity2_family_id,
        content: str,
        **extra,
    ) -> UUID:
        item_id = uuid4()
        self.items.append(PatchItem(
            id=item_id,
            seq_no=self._seq,
            action=PatchItemAction.CREATE_RELATION,
            payload={
                "entity1_family_id": str(entity1_family_id),
                "entity2_family_id": str(entity2_family_id),
                "content": content,
                **extra,
            },
        ))
        self._seq += 1
        return item_id

    def add_update_relation(self, family_id, new_content: str, **extra) -> UUID:
        item_id = uuid4()
        target_uuid = UUID(str(family_id)) if not isinstance(family_id, UUID) else family_id
        self.items.append(PatchItem(
            id=item_id,
            seq_no=self._seq,
            action=PatchItemAction.UPDATE_RELATION,
            target_family_id=target_uuid,
            payload={"content": new_content, **extra},
        ))
        self._seq += 1
        return item_id

    def to_patch(self, job_id: UUID | None = None) -> Patch:
        """Convert plan to a Patch record."""
        patch_id = uuid4()
        for item in self.items:
            item.patch_id = patch_id
        return Patch(
            id=patch_id,
            graph_space_id=self.graph_space_id,
            episode_id=self.episode_id,
            job_id=job_id,
            items=self.items,
        )

    @property
    def is_empty(self) -> bool:
        return len(self.items) == 0

    def summary(self) -> dict:
        actions = {}
        for item in self.items:
            key = item.action.value
            actions[key] = actions.get(key, 0) + 1
        return {"total_items": len(self.items), "actions": actions}
