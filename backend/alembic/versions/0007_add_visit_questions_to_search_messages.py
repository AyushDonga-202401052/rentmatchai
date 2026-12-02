"""Add visit_questions JSONB payload column to search_messages.

Revision ID: 0007_search_visit_questions
Revises: 0006_add_saved_visit_questions
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0007_search_visit_questions"
down_revision: Union[str, None] = "0006_add_saved_visit_questions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "search_messages",
        sa.Column("visit_questions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("search_messages", "visit_questions")
