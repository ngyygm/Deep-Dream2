"""Initial schema — all core tables.

Revision ID: 001_initial
Revises: None
Create Date: 2024-01-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Extensions ────────────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\"")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ── graph_spaces ──────────────────────────────────────────
    op.create_table(
        "graph_spaces",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_graph_spaces_name", "graph_spaces", ["name"], unique=True)

    # ── episodes ──────────────────────────────────────────────
    op.create_table(
        "episodes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("graph_space_id", UUID(as_uuid=True), sa.ForeignKey("graph_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("source", sa.String(500), server_default=""),
        sa.Column("episode_type", sa.String(50), server_default="narrative"),
        sa.Column("event_time", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("metadata", JSONB, server_default="{}"),
    )
    op.create_index("ix_episodes_graph_space", "episodes", ["graph_space_id"])
    op.create_index("ix_episodes_hash", "episodes", ["content_hash"])

    # ── entity_families ───────────────────────────────────────
    op.create_table(
        "entity_families",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("graph_space_id", UUID(as_uuid=True), sa.ForeignKey("graph_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("canonical_name", sa.String(500), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_entity_families_gs_name", "entity_families", ["graph_space_id", "name"], unique=True)

    # ── entity_versions ───────────────────────────────────────
    op.create_table(
        "entity_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("family_id", UUID(as_uuid=True), sa.ForeignKey("entity_families.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_no", sa.Integer, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("content_format", sa.String(20), server_default="markdown"),
        sa.Column("summary", sa.Text, server_default=""),
        sa.Column("attributes", JSONB, server_default="{}"),
        sa.Column("confidence", sa.Float, server_default="1.0"),
        sa.Column("embedding", sa.LargeBinary, nullable=True),
        sa.Column("source_document", sa.String(500), server_default=""),
        sa.Column("event_time", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_entity_versions_family", "entity_versions", ["family_id", "version_no"], unique=True)
    op.create_index("ix_entity_versions_valid", "entity_versions", ["valid_from", "valid_to"])

    # ── relation_families ─────────────────────────────────────
    op.create_table(
        "relation_families",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("graph_space_id", UUID(as_uuid=True), sa.ForeignKey("graph_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity1_family_id", UUID(as_uuid=True), sa.ForeignKey("entity_families.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity2_family_id", UUID(as_uuid=True), sa.ForeignKey("entity_families.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_relation_families_unique_pair",
        "relation_families",
        ["graph_space_id", "entity1_family_id", "entity2_family_id"],
        unique=True,
    )

    # ── relation_versions ─────────────────────────────────────
    op.create_table(
        "relation_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("family_id", UUID(as_uuid=True), sa.ForeignKey("relation_families.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_no", sa.Integer, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("content_format", sa.String(20), server_default="markdown"),
        sa.Column("summary", sa.Text, server_default=""),
        sa.Column("attributes", JSONB, server_default="{}"),
        sa.Column("confidence", sa.Float, server_default="1.0"),
        sa.Column("embedding", sa.LargeBinary, nullable=True),
        sa.Column("source_document", sa.String(500), server_default=""),
        sa.Column("provenance", JSONB, server_default="[]"),
        sa.Column("event_time", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_relation_versions_family", "relation_versions", ["family_id", "version_no"], unique=True)

    # ── episode_mentions ──────────────────────────────────────
    op.create_table(
        "episode_mentions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("episode_id", UUID(as_uuid=True), sa.ForeignKey("episodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_type", sa.String(20), nullable=False),  # entity | relation
        sa.Column("target_family_id", UUID(as_uuid=True), nullable=False),
        sa.Column("target_version_id", UUID(as_uuid=True), nullable=True),
        sa.Column("mention_context", sa.Text, server_default=""),
        sa.Column("confidence", sa.Float, server_default="1.0"),
    )
    op.create_index("ix_episode_mentions_episode", "episode_mentions", ["episode_id"])
    op.create_index("ix_episode_mentions_target", "episode_mentions", ["target_type", "target_family_id"])

    # ── patches ───────────────────────────────────────────────
    op.create_table(
        "patches",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("graph_space_id", UUID(as_uuid=True), sa.ForeignKey("graph_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("episode_id", UUID(as_uuid=True), sa.ForeignKey("episodes.id"), nullable=True),
        sa.Column("dream_session_id", UUID(as_uuid=True), nullable=True),
        sa.Column("job_id", UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_patches_status", "patches", ["graph_space_id", "status"])

    # ── patch_items ───────────────────────────────────────────
    op.create_table(
        "patch_items",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("patch_id", UUID(as_uuid=True), sa.ForeignKey("patches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("seq_no", sa.Integer, nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("target_family_id", UUID(as_uuid=True), nullable=True),
        sa.Column("target_version_id", UUID(as_uuid=True), nullable=True),
        sa.Column("payload", JSONB, server_default="{}"),
        sa.Column("diff_summary", sa.Text, server_default=""),
        sa.Column("reasoning", sa.Text, server_default=""),
    )
    op.create_index("ix_patch_items_patch", "patch_items", ["patch_id", "seq_no"])

    # ── jobs ──────────────────────────────────────────────────
    op.create_table(
        "jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("graph_space_id", UUID(as_uuid=True), sa.ForeignKey("graph_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), server_default="queued"),
        sa.Column("episode_id", UUID(as_uuid=True), nullable=True),
        sa.Column("dream_session_id", UUID(as_uuid=True), nullable=True),
        sa.Column("patch_id", UUID(as_uuid=True), nullable=True),
        sa.Column("error_message", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_gs_type", "jobs", ["graph_space_id", "job_type"])

    # ── job_steps ─────────────────────────────────────────────
    op.create_table(
        "job_steps",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("job_id", UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending"),
        sa.Column("weight", sa.Float, server_default="1.0"),
        sa.Column("progress", sa.Float, server_default="0.0"),
        sa.Column("error_message", sa.Text, server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_job_steps_job", "job_steps", ["job_id"])

    # ── dream_sessions ────────────────────────────────────────
    op.create_table(
        "dream_sessions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("graph_space_id", UUID(as_uuid=True), sa.ForeignKey("graph_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), server_default="idle"),
        sa.Column("strategies", JSONB, server_default="[]"),
        sa.Column("strategy_mode", sa.String(20), server_default="round_robin"),
        sa.Column("max_cycles", sa.Integer, server_default="10"),
        sa.Column("max_tool_calls_per_cycle", sa.Integer, server_default="15"),
        sa.Column("current_cycle", sa.Integer, server_default="0"),
        sa.Column("narrative", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── dream_proposals ───────────────────────────────────────
    op.create_table(
        "dream_proposals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("session_id", UUID(as_uuid=True), sa.ForeignKey("dream_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("strategy", sa.String(50), nullable=False),
        sa.Column("reasoning", sa.Text, server_default=""),
        sa.Column("evidence", JSONB, server_default="[]"),
        sa.Column("proposed_patches", JSONB, server_default="[]"),
        sa.Column("confidence", sa.Float, server_default="0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_dream_proposals_session", "dream_proposals", ["session_id"])

    # ── llm_calls ─────────────────────────────────────────────
    op.create_table(
        "llm_calls",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("graph_space_id", UUID(as_uuid=True), sa.ForeignKey("graph_spaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", UUID(as_uuid=True), nullable=True),
        sa.Column("dream_session_id", UUID(as_uuid=True), nullable=True),
        sa.Column("model", sa.String(100), server_default=""),
        sa.Column("provider", sa.String(50), server_default=""),
        sa.Column("prompt_tokens", sa.Integer, server_default="0"),
        sa.Column("completion_tokens", sa.Integer, server_default="0"),
        sa.Column("latency_ms", sa.Integer, server_default="0"),
        sa.Column("request_summary", sa.Text, server_default=""),
        sa.Column("response_hash", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_llm_calls_job", "llm_calls", ["job_id"])


def downgrade() -> None:
    op.drop_table("llm_calls")
    op.drop_table("dream_proposals")
    op.drop_table("dream_sessions")
    op.drop_table("job_steps")
    op.drop_table("jobs")
    op.drop_table("patch_items")
    op.drop_table("patches")
    op.drop_table("episode_mentions")
    op.drop_table("relation_versions")
    op.drop_table("relation_families")
    op.drop_table("entity_versions")
    op.drop_table("entity_families")
    op.drop_table("episodes")
    op.drop_table("graph_spaces")
    op.execute("DROP EXTENSION IF EXISTS vector")
    op.execute("DROP EXTENSION IF EXISTS \"uuid-ossp\"")
