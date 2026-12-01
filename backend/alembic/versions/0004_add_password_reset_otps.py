"""Add password_reset_otps table for 6-digit OTP password reset flow.

Revision ID: 0004_add_password_reset_otps
Revises: 0003_add_ai_search_tables
Create Date: 2026-12-01 23:20:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_add_password_reset_otps"
down_revision: Union[str, None] = "0003_add_ai_search_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "password_reset_otps",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("otp_hash", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.text("FALSE"), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("attempts >= 0", name="password_reset_otps_nonnegative_attempts"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_password_reset_otps_email_created",
        "password_reset_otps",
        ["email", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "idx_password_reset_otps_user",
        "password_reset_otps",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("idx_password_reset_otps_user", table_name="password_reset_otps")
    op.drop_index("idx_password_reset_otps_email_created", table_name="password_reset_otps")
    op.drop_table("password_reset_otps")

