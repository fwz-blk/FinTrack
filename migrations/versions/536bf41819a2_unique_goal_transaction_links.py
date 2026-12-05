"""Keep a transaction linked to at most one goal contribution."""

from alembic import op
import sqlalchemy as sa

revision = "536bf41819a2"
down_revision = "4cf34bd82710"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(sa.text("""
        UPDATE goal_contributions SET transaction_id = NULL
        WHERE transaction_id IS NOT NULL AND id NOT IN (
            SELECT MIN(id) FROM goal_contributions
            WHERE transaction_id IS NOT NULL GROUP BY transaction_id
        )
    """))
    op.create_index("uq_goal_contributions_transaction", "goal_contributions", ["transaction_id"], unique=True)


def downgrade():
    op.drop_index("uq_goal_contributions_transaction", table_name="goal_contributions")
