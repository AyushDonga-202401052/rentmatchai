"""Add photo category column to uploaded_images and property_images.

Revision ID: 0009_image_category
Revises: 0008_uploaded_images
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009_image_category"
down_revision: Union[str, None] = "0008_uploaded_images"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "uploaded_images",
        sa.Column("category", sa.String(length=30), server_default=sa.text("'all'"), nullable=False),
    )
    op.add_column(
        "property_images",
        sa.Column("category", sa.String(length=30), server_default=sa.text("'all'"), nullable=False),
    )
    op.create_check_constraint(
        "property_images_valid_category",
        "property_images",
        "category IN ('all', 'washroom', 'hall', 'kitchen', 'outdoor')",
    )


def downgrade() -> None:
    op.drop_constraint("property_images_valid_category", "property_images", type_="check")
    op.drop_column("property_images", "category")
    op.drop_column("uploaded_images", "category")
