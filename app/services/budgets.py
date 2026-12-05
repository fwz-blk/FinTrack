from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from ..models import Transaction
from .finance import account_today, parse_amount, period_bounds


def budget_values(data, *, existing=None):
    if not hasattr(data, "get"):
        raise ValueError("Enter a budget object.")
    defaults = {"category": "All", "period": "monthly", "warning_threshold": 80, "rollover": False}
    values = {}
    for field in ("name", "amount", *defaults):
        if existing is not None and field not in data:
            continue
        value = data.get(field, defaults.get(field))
        if field in ("name", "category"):
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > 80:
                raise ValueError(f"Enter a valid budget {field}.")
            value = value.strip()
        elif field == "amount":
            value = parse_amount(value)
        elif field == "period":
            if value not in ("weekly", "monthly", "yearly"):
                raise ValueError("Choose weekly, monthly, or yearly.")
        elif field == "warning_threshold":
            if isinstance(value, str) and value.isdecimal():
                value = int(value)
            if type(value) is not int or not 1 <= value <= 100:
                raise ValueError("Warning threshold must be between 1 and 100.")
        elif not isinstance(value, bool):
            raise ValueError("Rollover must be true or false.")
        values[field] = value
    return values


def budget_periods(budget, user_id, start, end):
    first, _ = period_bounds(budget.period, start)
    previous = None
    if budget.rollover and first > date.min:
        previous, _ = period_bounds(budget.period, first - timedelta(days=1))
    query = Transaction.query.with_entities(Transaction.date, Transaction.amount).filter(
        Transaction.user_id == user_id, Transaction.transaction_type == "expense",
        Transaction.date >= (previous or first), Transaction.date <= end,
    )
    if budget.category != "All":
        query = query.filter(Transaction.category == budget.category)

    zero = Decimal("0.00")
    full_spending = defaultdict(lambda: zero)
    selected_spending = defaultdict(lambda: zero)
    for transaction_date, amount in query:
        period_start, _ = period_bounds(budget.period, transaction_date)
        full_spending[period_start] += amount
        if transaction_date >= start:
            selected_spending[period_start] += amount

    current = first
    while current <= end:
        _, period_end = period_bounds(budget.period, current)
        limit = budget.amount
        if budget.rollover and previous is not None:
            limit += max(zero, budget.amount - full_spending[previous])
        yield {
            "start": max(start, current),
            "end": min(end, period_end),
            "spent": selected_spending[current],
            "limit": limit,
        }
        if period_end >= end:
            break
        previous, current = current, period_end + timedelta(days=1)


def spent_for_budget(budget, user_id, reference=None):
    reference = reference or account_today(budget.user.timezone)
    start, end = period_bounds(budget.period, reference)
    row = next(budget_periods(budget, user_id, start, end))
    return row["spent"], row["limit"]
