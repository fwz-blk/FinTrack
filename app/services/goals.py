from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import GoalContribution, Transaction
from .finance import parse_amount, parse_date


def goal_values(data, *, existing=None):
    if not hasattr(data, "get"):
        raise ValueError("Enter a goal object.")
    values = {}
    defaults = {"saved_amount": 0, "deadline": None, "archived": False}
    for field in ("name", "target_amount", *defaults):
        if existing is not None and field not in data:
            continue
        value = data.get(field, defaults.get(field))
        if field == "name":
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > 120:
                raise ValueError("Enter a goal name of up to 120 characters.")
            value = value.strip()
        elif field in ("target_amount", "saved_amount"):
            value = parse_amount(value, allow_zero=field == "saved_amount")
        elif field == "deadline":
            value = parse_date(value) if value else None
        elif not isinstance(value, bool):
            raise ValueError("Archived must be true or false.")
        values[field] = value
    return values


def add_contribution(goal, data):
    if not hasattr(data, "get"):
        raise ValueError("Enter a contribution object.")
    if goal.archived:
        raise ValueError("Restore this goal before adding a contribution.")
    amount = parse_amount(data.get("amount"))
    contribution_date = parse_date(data.get("date"))
    note = data.get("note")
    if note is not None and (not isinstance(note, str) or len(note.strip()) > 255):
        raise ValueError("Enter a note of up to 255 characters.")
    transaction_id = data.get("transaction_id")
    if transaction_id not in (None, ""):
        if isinstance(transaction_id, str) and transaction_id.isascii() and transaction_id.isdecimal():
            transaction_id = int(transaction_id)
        if type(transaction_id) is not int or not 0 < transaction_id <= 2**63 - 1:
            raise ValueError("Choose a valid transaction.")
        transaction = Transaction.query.filter_by(id=transaction_id, user_id=goal.user_id).first()
        if transaction is None:
            raise ValueError("Choose a transaction from your account.")
        if amount > transaction.amount or contribution_date != transaction.date:
            raise ValueError("Use the transaction date and an amount no greater than the transaction.")
    else:
        transaction_id = None
    item = GoalContribution(
        user_id=goal.user_id, goal=goal, amount=amount, date=contribution_date,
        note=(note or "").strip() or None, transaction_id=transaction_id,
    )
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError("That transaction is already linked to a contribution.") from None
    return item
