from decimal import Decimal
from pathlib import Path

from flask import Blueprint, jsonify, render_template, request, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth.decorators import load_current_user
from ..auth.security import refresh_login
from ..extensions import db
from ..models import Bill, Budget, Goal, Transaction
from ..services.bills import advance_bill, bill_values, save_bill, set_bill_paid
from ..services.budgets import budget_values, spent_for_budget
from ..services.goals import add_contribution, goal_values
from ..services.profile import profile_data, update_profile
from ..services.presenters import budget_row, goal_row
from ..services.dashboard import calculate_dashboard
from ..services.finance import account_today, custom_dates, parse_date
from ..services.reports import build_report
from ..services.transactions import (
    TransactionError, delete_transactions, save_transaction, transaction_query, transaction_values,
)


api = Blueprint("api", __name__, url_prefix="/api/v1")


def _response(data=None, errors=None, meta=None, status=200):
    return jsonify({"data": data, "errors": errors or {}, "meta": meta or {}}), status


def _transaction_data(item):
    return {
        "id": item.id,
        "date": item.date.isoformat(),
        "type": item.transaction_type,
        "amount": str(item.amount),
        "amount_display": item.amount_display,
        "category": item.category,
        "account": item.account,
        "note": item.note,
        "recurring": item.recurring,
        "bill_id": item.bill_id,
    }


def _budget_data(item):
    spent, limit = spent_for_budget(item, item.user_id)
    row = budget_row(item, spent, limit, item.user.currency)
    return {
        "spent": str(spent),
        "effective_limit": str(limit),
        "status": row["status"],
        "percent": row["percent"],
        "id": item.id,
        "name": item.name,
        "amount": str(item.amount),
        "category": item.category,
        "period": item.period,
        "warning_threshold": item.warning_threshold,
        "rollover": item.rollover,
    }


def _goal_data(item):
    saved = item.saved_amount + sum((entry.amount for entry in item.contributions), Decimal("0.00"))
    return {
        "percent": goal_row(item)["progress_percent"],
        "id": item.id,
        "name": item.name,
        "target_amount": str(item.target_amount),
        "saved_amount": str(saved),
        "deadline": item.deadline.isoformat() if item.deadline else None,
        "archived": item.archived,
        "contributions": [
            {
                "id": entry.id, "amount": str(entry.amount), "date": entry.date.isoformat(),
                "note": entry.note, "transaction_id": entry.transaction_id,
            }
            for entry in sorted(item.contributions, key=lambda entry: (entry.date, entry.id), reverse=True)
        ],
    }


def _bill_data(item):
    return {
        "id": item.id,
        "name": item.name,
        "amount": str(item.amount),
        "due_date": item.due_date.isoformat(),
        "recurrence": item.recurrence,
        "category": item.category,
        "account": item.account,
        "paid": item.paid,
    }


@api.before_request
def authenticate_api():
    user = load_current_user()
    if user is None:
        return _response(errors={"authentication": "Login required."}, status=401)
    request.current_user = user


@api.get("/transactions")
def list_transactions():
    try:
        query = transaction_query(request.current_user.id, request.args)
    except TransactionError as error:
        return _response(errors={error.field: str(error)}, status=422)
    return _response([_transaction_data(item) for item in query])


@api.post("/transactions")
def create_transaction():
    try:
        values = transaction_values(request.get_json(silent=True))
    except TransactionError as error:
        return _response(errors={error.field: str(error)}, status=422)
    item = save_transaction(request.current_user.id, values)
    return _response(_transaction_data(item), status=201)


@api.route("/transactions/<int:item_id>", methods=["GET", "PUT", "DELETE"])
def transaction_detail(item_id):
    user_id = request.current_user.id
    item = Transaction.query.filter_by(id=item_id, user_id=user_id).first()
    if item is None:
        return _response(errors={"resource": "Transaction not found."}, status=404)
    if request.method == "GET":
        return _response(_transaction_data(item))
    if request.method == "DELETE":
        delete_transactions(user_id, [item_id])
        return _response({"deleted": True})
    try:
        values = transaction_values(request.get_json(silent=True), existing=item)
    except TransactionError as error:
        return _response(errors={error.field: str(error)}, status=422)
    save_transaction(user_id, values, transaction=item)
    return _response(_transaction_data(item))


@api.get("/budgets")
def list_budgets():
    return _response([_budget_data(item) for item in Budget.query.filter_by(user_id=request.current_user.id).all()])


@api.post("/budgets")
def create_budget():
    try:
        values = budget_values(request.get_json(silent=True))
    except ValueError as error:
        return _response(errors={"budget": str(error)}, status=422)
    item = Budget(user_id=request.current_user.id, **values)
    db.session.add(item)
    db.session.commit()
    return _response(_budget_data(item), status=201)


@api.route("/budgets/<int:item_id>", methods=["GET", "PUT", "DELETE"])
def budget_detail(item_id):
    item = Budget.query.filter_by(id=item_id, user_id=request.current_user.id).first()
    if item is None:
        return _response(errors={"resource": "Budget not found."}, status=404)
    if request.method == "GET":
        return _response(_budget_data(item))
    if request.method == "DELETE":
        db.session.delete(item)
        db.session.commit()
        return _response({"deleted": True})
    try:
        values = budget_values(request.get_json(silent=True), existing=item)
    except ValueError as error:
        return _response(errors={"budget": str(error)}, status=422)
    for key, value in values.items():
        setattr(item, key, value)
    db.session.commit()
    return _response(_budget_data(item))


@api.get("/goals")
def list_goals():
    return _response([_goal_data(item) for item in Goal.query.filter_by(user_id=request.current_user.id).all()])


@api.post("/goals")
def create_goal():
    try:
        values = goal_values(request.get_json(silent=True))
    except ValueError as error:
        return _response(errors={"goal": str(error)}, status=422)
    item = Goal(user_id=request.current_user.id, **values)
    db.session.add(item)
    db.session.commit()
    return _response(_goal_data(item), status=201)


@api.route("/goals/<int:item_id>", methods=["GET", "PUT", "DELETE"])
def goal_detail(item_id):
    item = Goal.query.filter_by(id=item_id, user_id=request.current_user.id).first()
    if item is None:
        return _response(errors={"resource": "Goal not found."}, status=404)
    if request.method == "GET":
        return _response(_goal_data(item))
    if request.method == "DELETE":
        db.session.delete(item)
        db.session.commit()
        return _response({"deleted": True})
    try:
        values = goal_values(request.get_json(silent=True), existing=item)
    except ValueError as error:
        return _response(errors={"goal": str(error)}, status=422)
    for key, value in values.items():
        setattr(item, key, value)
    db.session.commit()
    return _response(_goal_data(item))


@api.post("/goals/<int:item_id>/contributions")
def goal_contribution(item_id):
    goal = Goal.query.filter_by(id=item_id, user_id=request.current_user.id).first()
    if goal is None:
        return _response(errors={"resource": "Goal not found."}, status=404)
    try:
        item = add_contribution(goal, request.get_json(silent=True))
    except ValueError as error:
        return _response(errors={"contribution": str(error)}, status=422)
    return _response({
        "id": item.id, "goal_id": goal.id, "amount": str(item.amount),
        "transaction_id": item.transaction_id,
    }, status=201)


@api.get("/bills")
def list_bills():
    return _response([_bill_data(item) for item in Bill.query.filter_by(user_id=request.current_user.id).order_by(Bill.due_date).all()])


@api.post("/bills")
def create_bill():
    try:
        item = save_bill(request.current_user.id, bill_values(request.get_json(silent=True)))
    except ValueError as error:
        return _response(errors={"bill": str(error)}, status=422)
    return _response(_bill_data(item), status=201)


@api.route("/bills/<int:item_id>", methods=["GET", "PUT", "DELETE"])
def bill_detail(item_id):
    user_id = request.current_user.id
    item = Bill.query.filter_by(id=item_id, user_id=user_id).first()
    if item is None:
        return _response(errors={"resource": "Bill not found."}, status=404)
    if request.method == "GET":
        return _response(_bill_data(item))
    if request.method == "DELETE":
        db.session.delete(item)
        db.session.commit()
        return _response({"deleted": True})
    data = request.get_json(silent=True)
    try:
        values = bill_values(data, existing=item)
        if "paid" in data:
            if not isinstance(data["paid"], bool):
                raise ValueError("Choose paid or unpaid.")
            if values:
                raise ValueError("Update bill details and payment status in separate requests.")
            occurrence = parse_date(data["occurrence_date"]) if "occurrence_date" in data else None
            set_bill_paid(item, data["paid"], occurrence)
        else:
            save_bill(user_id, values, bill=item)
    except ValueError as error:
        return _response(errors={"bill": str(error)}, status=422)
    return _response(_bill_data(item))


@api.post("/bills/<int:item_id>/advance")
def advance_paid_bill(item_id):
    item = Bill.query.filter_by(id=item_id, user_id=request.current_user.id).first()
    if item is None:
        return _response(errors={"resource": "Bill not found."}, status=404)
    data = request.get_json(silent=True)
    try:
        advance_bill(item, parse_date(data.get("due_date") if isinstance(data, dict) else None))
    except (ValueError, OverflowError) as error:
        return _response(errors={"bill": str(error)}, status=422)
    return _response(_bill_data(item))


@api.get("/dashboard")
def api_dashboard():
    try:
        start, end = custom_dates(request.args.get("start"), request.args.get("end"))
    except ValueError as error:
        return _response(errors={"dates": str(error)}, status=422)
    user = request.current_user
    data = calculate_dashboard(
        user.id, currency=user.currency, period=request.args.get("period", "this_month"),
        start=start, end=end, today=account_today(user.timezone),
        show_budget_alerts=(user.preferences or {}).get("budget_alerts", True),
    )
    data.pop("transactions", None)
    # Preserve the JSON number types used by existing chart clients.
    for row in data["monthly_data"]:
        row["income"] = float(row["income"])
        row["expenses"] = float(row["expenses"])
    for row in data["category_data"]:
        row["percent"] = float(row["percent"])
        row["bar_percent"] = float(row["bar_percent"])
    for row in data["budget_warnings"]:
        row["remaining"] = float(row["remaining"])
    data["chart_max"] = float(data["chart_max"])
    return _response(data)


@api.get("/reports")
def api_reports():
    filter_name = request.args.get("filter", "current_month")
    try:
        start, end = custom_dates(request.args.get("start"), request.args.get("end"))
        if filter_name == "custom" and start is None:
            raise ValueError("Enter both dates for a custom report.")
    except ValueError as error:
        return _response(errors={"dates": str(error)}, status=422)
    user = request.current_user
    report = build_report(
        user.id, filter_name, start, end,
        today=account_today(user.timezone), currency=user.currency,
    )
    return _response({
        "filter": report["filter_label"],
        "currency": report["currency"],
        "start": report["start_value"],
        "end": report["end_value"],
        "income": str(report["income"]),
        "expenses": str(report["expenses"]),
        "savings": str(report["savings"]),
        "transaction_count": len(report["transactions"]),
        "budget_performance": [
            {
                "name": row["name"], "category": row["category"],
                "spent": str(row["spent"]), "limit": str(row["limit"]),
                "percent": row["percent"], "status": row["status"],
            }
            for row in report["budget_performance"]
        ],
        "category": [{"name": name, "amount": str(amount)} for name, amount in report["category"]],
        "account": [{"name": name, "amount": str(amount)} for name, amount in report["account"]],
        "monthly": [{key: str(value) if isinstance(value, Decimal) else value for key, value in row.items()} for row in report["monthly"]],
    })


@api.get("/settings")
def api_settings():
    return _response(profile_data(request.current_user))


@api.patch("/settings")
def update_settings():
    user = request.current_user
    try:
        update_profile(user, request.get_json(silent=True))
    except ValueError as error:
        return _response(errors={"profile": str(error)}, status=422)
    refresh_login(user)
    return _response(profile_data(user))


def register(app):
    app.register_blueprint(api)

    @app.get("/api/docs")
    def api_docs():
        return render_template("api_docs.html")

    @app.get("/api/openapi.yaml")
    def api_spec():
        return send_from_directory(Path(app.root_path).parent, "openapi.yaml", mimetype="application/yaml")
