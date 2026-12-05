from decimal import Decimal

from ..models import Budget, Goal
from .budgets import spent_for_budget
from .finance import account_today, money, period_bounds
from .ledger import summarize_ledger
from .presenters import budget_row, goal_row


PERIODS = {
    "this_week": "Current week",
    "this_month": "Current month",
    "this_year": "This year",
    "all_time": "All time",
}


def dashboard_range(period, start=None, end=None, today=None):
    today = today or account_today("UTC")
    if start and end:
        return min(start, end), max(start, end), "Custom range"
    if period == "all_time":
        return None, None, PERIODS[period]
    interval = {"this_week": "weekly", "this_year": "yearly"}.get(period, "monthly")
    start, end = period_bounds(interval, today)
    return start, end, PERIODS.get(period, PERIODS["this_month"])


def calculate_dashboard(user_id, currency="USD", period="this_month", start=None, end=None, today=None, *, show_budget_alerts=True):
    today = today or account_today("UTC")
    if not (start and end) and period not in PERIODS:
        period = "this_month"
    start, end, period_label = dashboard_range(period, start, end, today)
    ledger = summarize_ledger(user_id, start, end)
    transactions = ledger["transactions"]
    income, expenses, balance = ledger["income"], ledger["expenses"], ledger["savings"]
    savings_rate = (balance / income * 100) if income else Decimal("0.00")
    category_data = [
        {
            "name": name,
            "amount": money(amount, currency),
            "percent": round(amount / expenses * 100, 2),
            "bar_percent": amount / expenses * 100,
        }
        for name, amount in ledger["category"]
        if expenses
    ]

    budgets = []
    if show_budget_alerts:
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

    monthly_data = [
        {
            "label": row["month"],
            "income": row["income"],
            "expenses": row["expenses"],
            "income_display": money(row["income"], currency),
            "expenses_display": money(row["expenses"], currency),
        }
        for row in ledger["monthly"]
    ]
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
