import calendar
from datetime import date, timedelta

from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Bill, Transaction
from .finance import account_today, parse_amount, parse_date
from .transactions import delete_transactions


def next_due_date(value, recurrence, anchor_day=None):
    if recurrence == "weekly":
        return value + timedelta(weeks=1)
    months = 12 if recurrence == "yearly" else 1
    year, month = divmod(value.year * 12 + value.month - 1 + months, 12)
    month += 1
    day = min(anchor_day or value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def bill_values(data, *, existing=None):
    if not hasattr(data, "get"):
        raise ValueError("Enter a bill object.")
    values = {}
    for field, limit in (("name", 120), ("category", 80), ("account", 80)):
        if existing is not None and field not in data:
            continue
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise ValueError(f"Enter a valid {field} of up to {limit} characters.")
        values[field] = value.strip()
    if existing is None or "amount" in data:
        values["amount"] = parse_amount(data.get("amount"))
    if existing is None or "due_date" in data:
        due_date = parse_date(data.get("due_date"))
        if existing is None or due_date != existing.due_date:
            values.update(due_date=due_date, anchor_day=due_date.day)
    if existing is None or "recurrence" in data:
        recurrence = data.get("recurrence", "monthly")
        if recurrence not in ("weekly", "monthly", "yearly"):
            raise ValueError("Choose weekly, monthly, or yearly recurrence.")
        values["recurrence"] = recurrence
    if existing and existing.paid and "due_date" in values:
        raise ValueError("Advance or mark the current occurrence unpaid before changing its due date.")
    return values


def save_bill(user_id, values, *, bill=None):
    if bill is None:
        bill = Bill(user_id=user_id)
        db.session.add(bill)
    for field, value in values.items():
        setattr(bill, field, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError("A bill with that name already exists.") from None
    return bill


def set_bill_paid(bill, paid, due_date=None):
    if not isinstance(paid, bool):
        raise ValueError("Choose paid or unpaid.")
    if due_date is not None and due_date != bill.due_date:
        raise ValueError("The bill's due date has changed. Refresh and try again.")
    expense = Transaction.query.filter_by(
        user_id=bill.user_id, bill_id=bill.id, date=bill.due_date,
    ).first()
    bill.paid = paid
    if not paid and expense is not None:
        delete_transactions(bill.user_id, [expense.id])
        return
    if paid and expense is None:
        db.session.add(Transaction(
            user_id=bill.user_id, bill=bill, transaction_type="expense",
            amount=bill.amount, category=bill.category, account=bill.account,
            date=bill.due_date, note=f"Bill: {bill.name}", recurring=True,
        ))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # A concurrent retry may have recorded the same occurrence.
        if not bill.paid or not Transaction.query.filter_by(
            user_id=bill.user_id, bill_id=bill.id, date=bill.due_date,
        ).first():
            raise


def advance_bill(bill, due_date):
    if bill.due_date != due_date or not bill.paid:
        raise ValueError("Only the current paid occurrence can be advanced.")
    next_date = next_due_date(bill.due_date, bill.recurrence, bill.anchor_day)
    changed = Bill.query.filter_by(id=bill.id, due_date=due_date, paid=True).update(
        {"due_date": next_date, "paid": False}, synchronize_session=False,
    )
    if changed != 1:
        db.session.rollback()
        raise ValueError("The bill has already been advanced.")
    db.session.commit()


def upcoming_bills(user_id, today=None, days=30):
    today = today or account_today("UTC")
    return Bill.query.filter(
        Bill.user_id == user_id,
        Bill.due_date <= today + timedelta(days=days),
    ).order_by(Bill.due_date, Bill.id).all()
