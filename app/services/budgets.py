from decimal import Decimal

from ..models import Transaction
from .finance import account_today, period_bounds


def spent_for_budget(budget, user_id, reference=None):
    reference = reference or account_today(budget.user.timezone)
    start, end = period_bounds(budget.period, reference)
    query = Transaction.query.filter(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "expense",
        Transaction.date >= start,
        Transaction.date <= end,
    )
    if budget.category != "All":
        query = query.filter(Transaction.category == budget.category)
    spent = sum((transaction.amount for transaction in query.all()), Decimal("0.00"))
    limit = Decimal(budget.amount)
    if budget.rollover:
        previous_start, previous_end = period_bounds(budget.period, reference, -1)
        previous_query = Transaction.query.filter(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "expense",
            Transaction.date >= previous_start,
            Transaction.date <= previous_end,
        )
        if budget.category != "All":
            previous_query = previous_query.filter(Transaction.category == budget.category)
        previous_spent = sum(
            (transaction.amount for transaction in previous_query.all()), Decimal("0.00")
        )
        limit += max(Decimal("0.00"), Decimal(budget.amount) - previous_spent)
    return spent, limit
