"""Track bill occurrence dates and preserve recurrence anchors."""

from alembic import op
import sqlalchemy as sa

revision = "4cf34bd82710"
down_revision = "ab12cd34ef56"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("bills", sa.Column("anchor_day", sa.Integer(), nullable=True))
    db = op.get_bind()
    bills = sa.table(
        "bills", sa.column("id", sa.Integer), sa.column("due_date", sa.Date),
        sa.column("anchor_day", sa.Integer), sa.column("paid", sa.Boolean),
    )
    transactions = sa.table(
        "transactions", sa.column("id", sa.Integer),
        sa.column("bill_id", sa.Integer), sa.column("date", sa.Date),
    )
    occurrences = {}
    for item in db.execute(sa.select(transactions).where(transactions.c.bill_id.is_not(None)).order_by(transactions.c.id)).all():
        key = (item.bill_id, item.date)
        if key in occurrences:
            db.execute(transactions.update().where(transactions.c.id == item.id).values(bill_id=None))
        else:
            occurrences[key] = item.id
    for bill in db.execute(sa.select(bills)).all():
        db.execute(bills.update().where(bills.c.id == bill.id).values(
            anchor_day=bill.due_date.day, paid=(bill.id, bill.due_date) in occurrences,
        ))
    op.create_index("uq_transactions_bill_date", "transactions", ["bill_id", "date"], unique=True)


def downgrade():
    op.drop_index("uq_transactions_bill_date", table_name="transactions")
    op.drop_column("bills", "anchor_day")
