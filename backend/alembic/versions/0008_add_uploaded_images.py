"""Add uploaded_images table for compressed WebP thumbnail storage.

Revision ID: 0008_uploaded_images
Revises: 0007_search_visit_questions
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0008_uploaded_images"
down_revision: Union[str, None] = "0007_search_visit_questions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "uploaded_images",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("uploader_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("property_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mime_type", sa.String(length=50), server_default=sa.text("'image/webp'"), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("data_uri", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("LENGTH(TRIM(data_uri)) > 0", name="uploaded_images_data_not_empty"),
        sa.CheckConstraint("size_bytes > 0", name="uploaded_images_positive_size"),
        sa.ForeignKeyConstraint(["uploader_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["property_id"], ["properties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_uploaded_images_uploader", "uploaded_images", ["uploader_id"], unique=False)
    op.create_index("idx_uploaded_images_property", "uploaded_images", ["property_id"], unique=False)


def downgrade() -> None:
    op.drop_index("idx_uploaded_images_property", table_name="uploaded_images")
    op.drop_index("idx_uploaded_images_uploader", table_name="uploaded_images")
    op.drop_table("uploaded_images")
