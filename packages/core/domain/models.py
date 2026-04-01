"""Deep-Dream2 Core Domain Models — Pydantic V2."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────

class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobStepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ContentType(str, Enum):
    PLAIN = "plain"
    MARKDOWN = "markdown"


class PatchItemAction(str, Enum):
    CREATE_ENTITY = "create_entity"
    UPDATE_ENTITY = "update_entity"
    CREATE_RELATION = "create_relation"
    UPDATE_RELATION = "update_relation"
    DELETE_ENTITY = "delete_entity"
    DELETE_RELATION = "delete_relation"


class DreamSessionStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Graph Space ────────────────────────────────────────────────

class GraphSpace(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str
    description: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ── Episode ────────────────────────────────────────────────────

class Episode(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    graph_space_id: UUID
    content: str
    content_hash: str = ""
    source: str = ""
    episode_type: str = "narrative"  # narrative | fact | conversation | dream
    event_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata_: dict[str, Any] = Field(default_factory=dict, alias="metadata")


# ── Entity (Family + Version) ──────────────────────────────────

class EntityFamily(BaseModel):
    """Stable logical identity for an entity."""
    id: UUID = Field(default_factory=uuid4)
    graph_space_id: UUID
    name: str
    canonical_name: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EntityVersion(BaseModel):
    """Immutable version snapshot — bi-temporal."""
    id: UUID = Field(default_factory=uuid4)
    family_id: UUID  # FK → entity_families.id
    version_no: int = 1
    content: str
    content_format: ContentType = ContentType.MARKDOWN
    summary: str = ""
    attributes: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 1.0
    embedding: Optional[bytes] = None
    source_document: str = ""
    event_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None


# ── Relation (Family + Version) ────────────────────────────────

class RelationFamily(BaseModel):
    """Stable logical identity for a relation (undirected)."""
    id: UUID = Field(default_factory=uuid4)
    graph_space_id: UUID
    entity1_family_id: UUID
    entity2_family_id: UUID
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RelationVersion(BaseModel):
    """Immutable version snapshot — bi-temporal."""
    id: UUID = Field(default_factory=uuid4)
    family_id: UUID  # FK → relation_families.id
    version_no: int = 1
    content: str
    content_format: ContentType = ContentType.MARKDOWN
    summary: str = ""
    attributes: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 1.0
    embedding: Optional[bytes] = None
    source_document: str = ""
    provenance: list[dict[str, Any]] = Field(default_factory=list)
    event_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None


# ── Episode Mentions ───────────────────────────────────────────

class EpisodeMention(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    episode_id: UUID
    target_type: str  # "entity" | "relation"
    target_family_id: UUID
    target_version_id: Optional[UUID] = None
    mention_context: str = ""
    confidence: float = 1.0


# ── Patch System ───────────────────────────────────────────────

class PatchItem(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    patch_id: Optional[UUID] = None
    seq_no: int = 0
    action: PatchItemAction
    target_family_id: Optional[UUID] = None
    target_version_id: Optional[UUID] = None
    payload: dict[str, Any] = Field(default_factory=dict)
    diff_summary: str = ""
    reasoning: str = ""


class Patch(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    graph_space_id: UUID
    episode_id: Optional[UUID] = None
    dream_session_id: Optional[UUID] = None
    job_id: Optional[UUID] = None
    status: str = "pending"  # pending | approved | applied | rejected
    items: list[PatchItem] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    applied_at: Optional[datetime] = None


# ── Job State Machine ─────────────────────────────────────────

class JobStep(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    job_id: UUID
    name: str
    status: JobStepStatus = JobStepStatus.PENDING
    weight: float = 1.0
    progress: float = 0.0  # 0.0–1.0, monotonically increasing
    error_message: str = ""
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class Job(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    graph_space_id: UUID
    job_type: str  # ingest | dream | project | community | apply_patch
    status: JobStatus = JobStatus.QUEUED
    episode_id: Optional[UUID] = None
    dream_session_id: Optional[UUID] = None
    patch_id: Optional[UUID] = None
    error_message: str = ""
    steps: list[JobStep] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def overall_progress(self) -> float:
        if not self.steps:
            return 0.0
        total_weight = sum(s.weight for s in self.steps)
        if total_weight == 0:
            return 0.0
        return sum(s.weight * s.progress for s in self.steps) / total_weight


# ── Dream Session ──────────────────────────────────────────────

DREAM_STRATEGIES = {
    "free_association": "随机选取 2-3 个实体，自由联想寻找隐藏连接",
    "contrastive": "选取语义相近的实体，发现差异和对比关系",
    "temporal_bridge": "选取时间跨度大的实体，寻找时间演变路径",
    "cross_domain": "跨社区选取实体，发现跨领域连接",
    "orphan_adoption": "选取无关系或极少关系的实体，为它们找到归属",
    "hub_remix": "选取高连接度实体，发现非常规路径",
    "leap": "随机实体出发，经过随机中转，发现创意跳跃连接",
    "narrative": "选取可构成故事线的实体，构建叙事连接",
}


class DreamProposal(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    strategy: str
    reasoning: str = ""
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    proposed_patches: list[UUID] = Field(default_factory=list)
    confidence: float = 0.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DreamSession(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    graph_space_id: UUID
    status: DreamSessionStatus = DreamSessionStatus.IDLE
    strategies: list[str] = Field(
        default_factory=lambda: list(DREAM_STRATEGIES.keys())
    )
    strategy_mode: str = "round_robin"
    max_cycles: int = 10
    max_tool_calls_per_cycle: int = 15
    current_cycle: int = 0
    proposals: list[DreamProposal] = Field(default_factory=list)
    narrative: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


# ── LLM Call Record ───────────────────────────────────────────

class LLMCall(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    graph_space_id: UUID
    job_id: Optional[UUID] = None
    dream_session_id: Optional[UUID] = None
    model: str = ""
    provider: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    request_summary: str = ""
    response_hash: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
