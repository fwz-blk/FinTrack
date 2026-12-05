from pathlib import Path
from uuid import uuid4

from flask import current_app
from sqlalchemy import or_
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import Account, Bill, Category, GoalContribution, Transaction
from .finance import parse_amount, parse_date

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp"}


class TransactionError(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def transaction_choices(user_id):
    def names(model, column):
        saved = db.select(model.name).where(model.user_id == user_id)
        used = db.select(column).where(Transaction.user_id == user_id)
        return sorted(db.session.scalars(saved.union(used)))

    return {
        "categories": names(Category, Transaction.category),
        "accounts": names(Account, Transaction.account),
    }


def transaction_values(data, *, existing=None):
    if not hasattr(data, "get"):
        raise TransactionError("transaction", "Enter a transaction object.")
    fields = (
        ("type", "transaction_type"), ("amount", "amount"), ("date", "date"),
        ("category", "category"), ("account", "account"), ("note", "note"),
        ("recurring", "recurring"),
    )
    values = {}
    for field, attribute in fields:
        if existing is not None and field not in data:
            continue
        value = data.get(field, False if field == "recurring" else None)
        try:
            if field == "amount":
                value = parse_amount(value)
            elif field == "date":
                value = parse_date(value)
            elif field == "type":
                if value not in ("income", "expense"):
                    raise ValueError("Choose income or expense.")
            elif field == "recurring":
                if not isinstance(value, bool):
                    raise ValueError("Use true or false for recurring transactions.")
            else:
                limit = 255 if field == "note" else 80
                if field == "note" and value is None:
                    value = ""
                if not isinstance(value, str):
                    raise ValueError(f"Enter a valid {field}.")
                value = value.strip()
                if len(value) > limit or (not value and field != "note"):
                    raise ValueError(f"Enter a {field} of at most {limit} characters.")
                value = value or None
        except ValueError as error:
            raise TransactionError(field, str(error)) from error
        if existing is not None and existing.bill_id is not None and field in ("type", "date"):
            if value != getattr(existing, attribute):
                raise TransactionError(field, "The type and date are fixed for a bill payment.")
        linked = existing.goal_contribution if existing is not None and field in ("date", "amount") else None
        if linked and ((field == "date" and value != linked.date) or (field == "amount" and value < linked.amount)):
            raise TransactionError(field, "This change conflicts with a linked goal contribution.")
        values[attribute] = value
    return values


def transaction_query(user_id, filters):
    query = Transaction.query.filter_by(user_id=user_id)
    for field, column in (
        ("type", Transaction.transaction_type),
        ("category", Transaction.category),
        ("account", Transaction.account),
    ):
        value = filters.get(field, "").strip()
        if value:
            if field == "type" and value not in ("income", "expense"):
                raise TransactionError(field, "Choose income or expense.")
            query = query.filter(column == value)

    search = filters.get("search", "").strip()
    if search:
        query = query.filter(or_(
            Transaction.note.icontains(search, autoescape=True),
            Transaction.category.icontains(search, autoescape=True),
            Transaction.account.icontains(search, autoescape=True),
        ))

    for lower, upper, column, parse in (
        ("date_from", "date_to", Transaction.date, parse_date),
        ("min_amount", "max_amount", Transaction.amount, _parse_amount_filter),
    ):
        bounds = {}
        for field in (lower, upper):
            if filters.get(field):
                try:
                    bounds[field] = parse(filters[field])
                except ValueError as error:
                    raise TransactionError(field, str(error)) from error
        if lower in bounds and upper in bounds and bounds[lower] > bounds[upper]:
            raise TransactionError(upper, "The end of the range must be at or after the start.")
        if lower in bounds:
            query = query.filter(column >= bounds[lower])
        if upper in bounds:
            query = query.filter(column <= bounds[upper])
    return query.order_by(Transaction.date.desc(), Transaction.id.desc())


def _parse_amount_filter(value):
    return parse_amount(value, allow_zero=True)


def attachment_directory(user_id):
    root = current_app.config.get("TRANSACTION_UPLOAD_ROOT") or Path(current_app.instance_path) / "uploads"
    return Path(root) / str(user_id)


def _remove_file(path):
    try:
        path.unlink(missing_ok=True)
    except OSError:
        current_app.logger.exception("Could not remove transaction receipt")


def _remove_unused_receipts(user_id, filenames):
    for filename in filenames:
        if not Transaction.query.filter_by(user_id=user_id, attachment_filename=filename).first():
            _remove_file(attachment_directory(user_id) / filename)


def save_transaction(user_id, values, *, transaction=None, upload=None, remove_receipt=False):
    previous_filename = transaction.attachment_filename if transaction else None
    new_path = None
    try:
        if upload and upload.filename:
            suffix = Path(secure_filename(upload.filename)).suffix.lower().removeprefix(".")
            if suffix not in ALLOWED_EXTENSIONS:
                raise TransactionError("attachment", "Attachments must be PDF, PNG, JPG, JPEG, or WEBP files.")
            directory = attachment_directory(user_id)
            directory.mkdir(parents=True, exist_ok=True)
            new_path = directory / f"{uuid4().hex}.{suffix}"
            upload.save(new_path)

        if transaction is None:
            transaction = Transaction(user_id=user_id)
            db.session.add(transaction)
        for attribute, value in values.items():
            setattr(transaction, attribute, value)
        if new_path or remove_receipt:
            transaction.attachment_filename = new_path.name if new_path else None
        db.session.commit()
    except Exception:
        db.session.rollback()
        if new_path:
            _remove_file(new_path)
        raise

    if previous_filename and previous_filename != transaction.attachment_filename:
        _remove_unused_receipts(user_id, {previous_filename})
    return transaction


def delete_transactions(user_id, ids):
    if not ids:
        return 0
    transactions = Transaction.query.filter(
        Transaction.user_id == user_id, Transaction.id.in_(ids)
    ).all()
    if not transactions:
        return 0
    filenames = {item.attachment_filename for item in transactions if item.attachment_filename}
    owned_ids = [item.id for item in transactions]
    GoalContribution.query.filter(
        GoalContribution.user_id == user_id,
        GoalContribution.transaction_id.in_(owned_ids),
    ).update({"transaction_id": None}, synchronize_session="fetch")
    for transaction in transactions:
        if transaction.bill_id is not None:
            Bill.query.filter_by(
                id=transaction.bill_id, user_id=user_id, due_date=transaction.date,
            ).update({"paid": False}, synchronize_session="fetch")
        db.session.delete(transaction)
    db.session.commit()
    _remove_unused_receipts(user_id, filenames)
    return len(transactions)
