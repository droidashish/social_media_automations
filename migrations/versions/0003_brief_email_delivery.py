"""Track email delivery outcome and provider message id."""
from alembic import op

revision = "0003_brief_email_delivery"
down_revision = "0002_llm_analysis"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE daily_briefs ADD COLUMN IF NOT EXISTS email_error TEXT")
    op.execute("ALTER TABLE daily_briefs ADD COLUMN IF NOT EXISTS provider_message_id VARCHAR(200)")


def downgrade() -> None:
    op.execute("ALTER TABLE daily_briefs DROP COLUMN IF EXISTS provider_message_id")
    op.execute("ALTER TABLE daily_briefs DROP COLUMN IF EXISTS email_error")
