from collections import defaultdict
from datetime import date
from decimal import Decimal

from ..models import Transaction

ZERO = Decimal("0.00")


def summarize_ledger(user_id, start=None, end=None):
    query = Transaction.query.filter_by(user_id=user_id)
    if start is not None:
        query = query.filter(Transaction.date >= start)
    if end is not None:
        query = query.filter(Transaction.date <= end)
    transactions = query.order_by(Transaction.date.desc(), Transaction.id.desc()).all()

    income = expenses = ZERO
    categories = defaultdict(lambda: ZERO)
    accounts = defaultdict(lambda: ZERO)
    monthly_income = defaultdict(lambda: ZERO)
    monthly_expenses = defaultdict(lambda: ZERO)
    for item in transactions:
        month = item.date.replace(day=1)
        if item.transaction_type == "income":
            income += item.amount
            monthly_income[month] += item.amount
        else:
            expenses += item.amount
            monthly_expenses[month] += item.amount
            categories[item.category] += item.amount
            accounts[item.account] += item.amount

    monthly = []
    if transactions:
        current = (start or transactions[-1].date).replace(day=1)
        last = (end or transactions[0].date).replace(day=1)
        while True:
            month_income = monthly_income[current]
            month_expenses = monthly_expenses[current]
            monthly.append({
                "month": current.strftime("%b %Y"),
                "income": month_income,
                "expenses": month_expenses,
                "savings": month_income - month_expenses,
            })
            if current == last:
                break
            year, month = divmod(current.year * 12 + current.month, 12)
            current = date(year, month + 1, 1)

    return {
        "transactions": transactions,
        "income": income,
        "expenses": expenses,
        "savings": income - expenses,
        "category": sorted(categories.items(), key=lambda item: (-item[1], item[0])),
        "account": sorted(accounts.items(), key=lambda item: (-item[1], item[0])),
        "monthly": monthly,
    }
