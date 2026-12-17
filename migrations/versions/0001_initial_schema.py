"""Initial content intelligence schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-17
"""
from alembic import op
from app.database.models import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
