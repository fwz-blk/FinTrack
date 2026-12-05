from collections import defaultdict
from datetime import date
from decimal import Decimal

from ..models import Budget, Goal, Transaction
from .budgets import spent_for_budget
from .finance import account_today, money, period_bounds
from .presenters import budget_row, goal_row


PERIODS = {
    "this_week": "Current week",
    "this_month": "Current month",
    "this_year": "This year",
    "all_time": "All time",
}


def _month_start(value):
    return value.replace(day=1)


def dashboard_range(period, start=None, end=None, today=None):
    today = today or account_today("UTC")
    if start and end:
        return min(start, end), max(start, end), "Custom range"
    if period == "all_time":
        return None, None, PERIODS[period]
    interval = {"this_week": "weekly", "this_year": "yearly"}.get(period, "monthly")
    start, end = period_bounds(interval, today)
    return start, end, PERIODS.get(period, PERIODS["this_month"])


def _month_series(transactions, start, end, currency):
    if not transactions:
        return []
    first = _month_start(start or min(item.date for item in transactions))
    last = _month_start(end or max(item.date for item in transactions))
    values = defaultdict(lambda: {"income": Decimal("0.00"), "expenses": Decimal("0.00")})
    for transaction in transactions:
        key = _month_start(transaction.date)
        values[key][
            "income" if transaction.transaction_type == "income" else "expenses"
        ] += transaction.amount
    result = []
    current = first
    while current <= last:
        result.append(
            {
                "label": current.strftime("%b %Y"),
                "income": values[current]["income"],
                "expenses": values[current]["expenses"],
                "income_display": money(values[current]["income"], currency),
                "expenses_display": money(values[current]["expenses"], currency),
            }
        )
        if current == last:
            break
        current = (
            date(current.year + 1, 1, 1)
            if current.month == 12
            else date(current.year, current.month + 1, 1)
        )
    return result


def calculate_dashboard(user_id, currency="USD", period="this_month", start=None, end=None, today=None):
    today = today or account_today("UTC")
    if not (start and end) and period not in PERIODS:
        period = "this_month"
    start, end, period_label = dashboard_range(period, start, end, today)
    query = Transaction.query.filter_by(user_id=user_id)
    if start:
        query = query.filter(Transaction.date >= start, Transaction.date <= end)
    transactions = query.order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    income = sum(
        (item.amount for item in transactions if item.transaction_type == "income"),
        Decimal("0.00"),
    )
    expenses = sum(
        (item.amount for item in transactions if item.transaction_type == "expense"),
        Decimal("0.00"),
    )
    balance = income - expenses
    savings_rate = (balance / income * 100) if income else Decimal("0.00")

    categories = defaultdict(Decimal)
    for item in transactions:
        if item.transaction_type == "expense":
            categories[item.category] += item.amount
    category_total = sum(categories.values(), Decimal("0.00"))
    category_data = [
        {
            "name": name,
            "amount": money(amount, currency),
            "percent": round(amount / category_total * 100, 2) if category_total else 0,
        }
        for name, amount in sorted(categories.items(), key=lambda entry: entry[1], reverse=True)
    ]

    budgets = []
    for budget in Budget.query.filter_by(user_id=user_id).order_by(Budget.id.desc()).all():
        spent, limit = spent_for_budget(budget, user_id, today)
        row = budget_row(budget, spent, limit, currency)
        if row["status"] != "On track":
            budgets.append(row)

    goals = []
    for goal in Goal.query.filter_by(user_id=user_id, archived=False).order_by(Goal.id.desc()).all():
        row = goal_row(goal, currency, today)
        goals.append({
            "name": row["name"],
            "percent": row["progress_percent"],
            "amount": row["amount"],
            "tone": row["tone"],
        })

    monthly_data = _month_series(transactions, start, end, currency)
    return {
        "period": period,
        "period_label": period_label,
        "start": start,
        "end": end,
        "has_data": bool(transactions),
        "transactions": transactions,
        "totals": {
            "balance": money(balance, currency),
            "income": money(income, currency),
            "expenses": money(expenses, currency),
            "savings_rate": f"{savings_rate:.1f}%",
        },
        "category_data": category_data,
        "monthly_data": monthly_data,
        "chart_max": max(
            (
                max(item["income"], item["expenses"])
                for item in monthly_data
            ),
            default=0,
        ),
        "budget_warnings": budgets,
        "goal_progress": goals,
    }
