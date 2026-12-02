"""Add user- and property-specific saved visit questions.

Revision ID: 0006_add_saved_visit_questions
Revises: 0005_add_email_verification_otps
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0006_add_saved_visit_questions"
down_revision: Union[str, None] = "0005_add_email_verification_otps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "saved_visit_questions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("property_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_text", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "LENGTH(TRIM(question_text)) > 0",
            name="saved_visit_questions_text_not_empty",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "property_id",
            "question_text",
            name="uq_saved_visit_questions_user_property_text",
        ),
    )
    op.create_index(
        "idx_saved_visit_questions_property",
        "saved_visit_questions",
        ["property_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_saved_visit_questions_property", table_name="saved_visit_questions")
    op.drop_table("saved_visit_questions")
