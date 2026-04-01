"""Add dream proposals table and missing columns.

Revision ID: 002_dream_proposals
Revises: 001_initial
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "002_dream_proposals"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # dream_proposals table
    op.create_table(
        "dream_proposals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("session_id", UUID(as_uuid=True), sa.ForeignKey("dream_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("strategy", sa.String(50), nullable=False),
        sa.Column("reasoning", sa.Text, server_default=""),
        sa.Column("evidence", JSONB, server_default="[]"),
        sa.Column("confidence", sa.Float, server_default="0.0"),
        sa.Column("status", sa.String(20), server_default="proposed"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_dream_proposals_session", "dream_proposals", ["session_id"])


def downgrade() -> None:
    op.drop_table("dream_proposals")
