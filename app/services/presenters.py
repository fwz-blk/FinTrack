from decimal import Decimal

from .finance import account_today, money


def budget_row(budget, spent=None, limit=None, currency="USD"):
    total = limit if limit is not None else budget.amount
    spent = budget.spent if spent is None else spent
    raw_percent = 0 if total <= 0 else int((spent / total) * 100)
    percent = max(0, raw_percent)
    if spent > total:
        tone = "red"
    elif percent >= budget.warning_threshold:
        tone = "orange"
    else:
        tone = "green"
    return {
        "id": budget.id,
        "name": budget.name,
        "category": budget.category,
        "period": budget.period,
        "rollover": budget.rollover,
        "warning_threshold": budget.warning_threshold,
        "spent": f"{money(spent, currency)} / {money(total, currency)}",
        "percent": percent,
        "tone": tone,
        "remaining": total - spent,
        "status": "Over budget" if spent > total else "Near limit" if percent >= budget.warning_threshold else "On track",
    }


def goal_row(goal, currency="USD", today=None):
    today = today or account_today(goal.user.timezone)
    target = goal.target_amount
    contribution_total = sum(
        (contribution.amount for contribution in goal.contributions),
        Decimal("0.00"),
    )
    saved = goal.saved_amount + contribution_total
    percent = 0 if target <= 0 else min(100, int((saved / target) * 100))
    remaining = max(Decimal("0.00"), goal.target_amount - saved)
    deadline_passed = goal.deadline is not None and goal.deadline < today
    if goal.deadline and not deadline_passed and remaining > 0:
        months = max(
            1,
            (goal.deadline.year - today.year) * 12
            + goal.deadline.month
            - today.month
            + (1 if goal.deadline.day >= today.day else 0),
        )
        monthly_required = remaining / months
    else:
        monthly_required = None
    return {
        "id": goal.id,
        "name": goal.name,
        "deadline": goal.deadline.strftime("%b %d, %Y") if goal.deadline else "No deadline",
        "percent": f"{percent}%",
        "progress_percent": percent,
        "amount": f"{money(saved, currency)} / {money(target, currency)}",
        "monthly_required": money(monthly_required, currency) if monthly_required is not None else None,
        "deadline_passed": deadline_passed,
        "tone": "green" if percent >= 100 else "blue" if percent >= 50 else "",
        "complete": percent >= 100,
        "archived": goal.archived,
        "history": [
            {
                "amount": contribution.amount,
                "date": contribution.date.strftime("%d %b %Y"),
                "note": contribution.note,
            }
            for contribution in sorted(goal.contributions, key=lambda item: item.date, reverse=True)
        ],
    }
