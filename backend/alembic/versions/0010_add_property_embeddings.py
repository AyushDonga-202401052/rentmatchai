"""Add embedding and embedding_model columns to properties.

Revision ID: 0010_property_embeddings
Revises: 0009_image_category
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0010_property_embeddings"
down_revision: Union[str, None] = "0009_image_category"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("properties", sa.Column("embedding", sa.JSON(), nullable=True))
    op.add_column("properties", sa.Column("embedding_model", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("properties", "embedding_model")
    op.drop_column("properties", "embedding")
