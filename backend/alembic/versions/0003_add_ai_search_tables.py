"""Add search_sessions and search_messages tables for AI Search history.

Revision ID: 0003_add_ai_search_tables
Revises: 0002_make_last_name_optional
Create Date: 2026-12-01 02:20:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_add_ai_search_tables"
down_revision: Union[str, None] = "0002_make_last_name_optional"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "search_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("preview_prompt", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("LENGTH(TRIM(title)) > 0", name="search_sessions_title_not_empty"),
        sa.CheckConstraint("LENGTH(TRIM(preview_prompt)) > 0", name="search_sessions_prompt_not_empty"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_search_sessions_user_updated",
        "search_sessions",
        ["user_id", sa.text("updated_at DESC")],
        unique=False,
    )

    op.create_table(
        "search_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("parsed_filters", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("matched_properties", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="search_messages_valid_role"),
        sa.CheckConstraint("LENGTH(TRIM(content)) > 0", name="search_messages_content_not_empty"),
        sa.ForeignKeyConstraint(["session_id"], ["search_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_search_messages_session_created",
        "search_messages",
        ["session_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_search_messages_session_created", table_name="search_messages")
    op.drop_table("search_messages")
    op.drop_index("idx_search_sessions_user_updated", table_name="search_sessions")
    op.drop_table("search_sessions")
