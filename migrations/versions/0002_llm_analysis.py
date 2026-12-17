"""Persist analysis scores, editorial notes, and provider usage.

Revision ID: 0002_llm_analysis
Revises: 0001_initial_schema
"""
from alembic import op

revision = "0002_llm_analysis"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # IF NOT EXISTS also supports installations whose initial metadata-created schema
    # already includes these fields.
    op.execute("ALTER TABLE content_items ADD COLUMN IF NOT EXISTS subcategory VARCHAR(150)")
    op.execute("ALTER TABLE content_items ADD COLUMN IF NOT EXISTS geography VARCHAR(100)")
    op.execute("ALTER TABLE content_items ADD COLUMN IF NOT EXISTS why_it_matters TEXT")
    op.execute("ALTER TABLE content_items ADD COLUMN IF NOT EXISTS interesting_insight TEXT")
    op.execute("ALTER TABLE content_items ADD COLUMN IF NOT EXISTS fact_opinion VARCHAR(20)")
    op.execute("ALTER TABLE content_items ADD COLUMN IF NOT EXISTS evidence_confidence VARCHAR(20)")
    op.execute("ALTER TABLE content_items ADD COLUMN IF NOT EXISTS insight_density_score FLOAT")
    op.execute("""
        CREATE TABLE IF NOT EXISTS llm_usage (
            id UUID PRIMARY KEY,
            provider VARCHAR(50) NOT NULL,
            model VARCHAR(200) NOT NULL,
            operation VARCHAR(50) NOT NULL,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            estimated_cost_usd FLOAT,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS llm_usage")
    op.execute("ALTER TABLE content_items DROP COLUMN IF EXISTS insight_density_score")
    op.execute("ALTER TABLE content_items DROP COLUMN IF EXISTS evidence_confidence")
    op.execute("ALTER TABLE content_items DROP COLUMN IF EXISTS fact_opinion")
    op.execute("ALTER TABLE content_items DROP COLUMN IF EXISTS interesting_insight")
    op.execute("ALTER TABLE content_items DROP COLUMN IF EXISTS why_it_matters")
    op.execute("ALTER TABLE content_items DROP COLUMN IF EXISTS geography")
    op.execute("ALTER TABLE content_items DROP COLUMN IF EXISTS subcategory")
