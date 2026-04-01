"""dream-code planner — intent → tool call plan."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Intent(str, Enum):
    INGEST = "INGEST"
    SEARCH = "SEARCH"
    DREAM = "DREAM"
    CONSOLIDATE = "CONSOLIDATE"
    INSPECT = "INSPECT"
    MULTI_STEP = "MULTI_STEP"


class ToolCallStep(BaseModel):
    tool: str  # memory_ingest / memory_search / dream_trigger / patch_review / entity_inspect
    arguments: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[int] = Field(default_factory=list)


class ToolCallPlan(BaseModel):
    steps: list[ToolCallStep]
