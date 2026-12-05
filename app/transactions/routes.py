import csv
import io

from flask import (
    abort,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from ..auth.decorators import login_required
from ..extensions import db
from ..models import Account, Category, Transaction
from ..services.transactions import (
    TransactionError,
    attachment_directory,
    delete_transactions,
    save_transaction,
    transaction_query,
    transaction_values,
)


def _form_values(form, *, existing=None):
    return transaction_values({
        "type": form.get("transaction_type", "expense"),
        "amount": form.get("amount"),
        "date": form.get("date"),
        "category": form.get("category"),
        "account": form.get("account"),
        "note": form.get("note"),
        "recurring": form.get("recurring") == "on",
    }, existing=existing)


def register(app):
    @app.route("/transactions", methods=["GET", "POST"])
    @login_required
    def transactions():
        if request.method == "POST":
            wants_json = request.accept_mimetypes.best_match(["text/html", "application/json"]) == "application/json"
            try:
                save_transaction(
                    session["user_id"], _form_values(request.form),
                    upload=request.files.get("attachment"),
                )
            except TransactionError as error:
                if wants_json:
                    return jsonify(error=str(error)), 422
                flash(str(error))
                return redirect(url_for("transactions"))
            except OSError:
                current_app.logger.exception("Could not save transaction receipt")
                message = "Could not save the receipt. Your transaction was not added."
                if wants_json:
                    return jsonify(error=message), 500
                flash(message)
                return redirect(url_for("transactions"))
            flash("Transaction added.")
            if wants_json:
                return jsonify(saved=True), 201
            return redirect(url_for("transactions"))

        try:
            query = transaction_query(session["user_id"], request.args)
        except TransactionError as error:
            flash(str(error))
            return redirect(url_for("transactions"))
        page = request.args.get("page", 1, type=int)
        pagination = query.paginate(page=max(1, page), per_page=10, error_out=False)
        if pagination.page > max(1, pagination.pages):
            filters = request.args.to_dict()
            filters["page"] = max(1, pagination.pages)
            return redirect(url_for("transactions", **filters))
        return render_template(
            "transactions.html",
            transactions=pagination.items,
            pagination=pagination,
            search=request.args.get("search", ""),
            selected_type=request.args.get("type", ""),
            selected_category=request.args.get("category", ""),
            selected_account=request.args.get("account", ""),
            date_from=request.args.get("date_from", ""),
            date_to=request.args.get("date_to", ""),
            min_amount=request.args.get("min_amount", ""),
            max_amount=request.args.get("max_amount", ""),
        )

    @app.route("/transactions/<int:transaction_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_transaction(transaction_id):
        transaction = Transaction.query.filter_by(
            id=transaction_id, user_id=session["user_id"]
        ).first_or_404()
        if request.method == "POST":
            try:
                save_transaction(
                    session["user_id"], _form_values(request.form, existing=transaction), transaction=transaction,
                    upload=request.files.get("attachment"),
                    remove_receipt=request.form.get("remove_receipt") == "on",
                )
            except TransactionError as error:
                flash(str(error))
                return redirect(url_for("edit_transaction", transaction_id=transaction_id))
            except OSError:
                current_app.logger.exception("Could not save transaction receipt")
                flash("Could not save the receipt. Your transaction was not changed.")
                return redirect(url_for("edit_transaction", transaction_id=transaction_id))
            flash("Transaction updated.")
            return redirect(url_for("transactions"))
        return render_template("transaction_edit.html", transaction=transaction)

    @app.post("/transactions/<int:transaction_id>/delete")
    @login_required
    def delete_transaction(transaction_id):
        if not delete_transactions(session["user_id"], [transaction_id]):
            abort(404)
        flash("Transaction deleted.")
        return redirect(url_for("transactions"))

    @app.post("/transactions/bulk-delete")
    @login_required
    def bulk_delete_transactions():
        ids = set()
        for value in request.form.getlist("transaction_ids"):
            try:
                item_id = int(value)
            except ValueError:
                continue
            if 0 < item_id <= 2**63 - 1:
                ids.add(item_id)
        count = delete_transactions(session["user_id"], ids)
        flash(f"{count} transaction(s) deleted.")
        return redirect(url_for("transactions"))

    @app.get("/transactions/export")
    @login_required
    def export_transactions():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["date", "type", "amount", "category", "account", "note", "recurring", "currency"])
        try:
            query = transaction_query(session["user_id"], request.args)
        except TransactionError as error:
            abort(400, description=str(error))
        for transaction in query:
            writer.writerow(
                [
                    transaction.date.isoformat(),
                    transaction.transaction_type,
                    transaction.amount,
                    transaction.category,
                    transaction.account,
                    transaction.note or "",
                    transaction.recurring,
                    g.current_user.currency,
                ]
            )
        response = app.response_class(output.getvalue(), mimetype="text/csv")
        response.headers["Content-Disposition"] = "attachment; filename=transactions.csv"
        return response

    @app.post("/transactions/import")
    @login_required
    def import_transactions():
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            flash("Choose a CSV file to import.")
            return redirect(url_for("transactions"))
        created = skipped = 0
        try:
            rows = csv.DictReader(io.TextIOWrapper(uploaded.stream, encoding="utf-8-sig"))
            required = {"date", "type", "amount", "category", "account"}
            if not required.issubset(set(rows.fieldnames or [])):
                raise ValueError("CSV must include date, type, amount, category, and account columns.")
            for row in rows:
                try:
                    recurring = (row.get("recurring") or "").strip().lower()
                    if recurring not in {"", "false", "true", "0", "1", "off", "on", "no", "yes"}:
                        raise ValueError("Invalid recurring value.")
                    currency = (row.get("currency") or "").strip().upper()
                    if currency and currency != g.current_user.currency:
                        raise ValueError("CSV currency differs from the account currency.")
                    values = transaction_values({
                        **row,
                        "recurring": recurring in {"true", "1", "on", "yes"},
                    })
                except ValueError:
                    skipped += 1
                    continue
                duplicate = Transaction.query.filter_by(
                    user_id=session["user_id"],
                    date=values["date"],
                    transaction_type=values["transaction_type"],
                    amount=values["amount"],
                    category=values["category"],
                    account=values["account"],
                    note=values["note"],
                    recurring=values["recurring"],
                ).first()
                if duplicate:
                    skipped += 1
                    continue
                db.session.add(Transaction(user_id=session["user_id"], **values))
                created += 1
            db.session.commit()
        except (UnicodeDecodeError, csv.Error, ValueError) as error:
            db.session.rollback()
            flash(str(error))
            return redirect(url_for("transactions"))
        flash(f"Imported {created} transaction(s); skipped {skipped}.")
        return redirect(url_for("transactions"))

    @app.post("/transactions/categories")
    @login_required
    def create_category():
        name = request.form.get("name", "").strip()
        if len(name) > 80:
            flash("Use a category name of at most 80 characters.")
        elif name and not Category.query.filter_by(user_id=session["user_id"], name=name).first():
            db.session.add(Category(user_id=session["user_id"], name=name))
            db.session.commit()
            flash("Category added.")
        return redirect(url_for("transactions"))

    @app.post("/transactions/accounts")
    @login_required
    def create_account():
        name = request.form.get("name", "").strip()
        if len(name) > 80:
            flash("Use an account name of at most 80 characters.")
        elif name and not Account.query.filter_by(user_id=session["user_id"], name=name).first():
            db.session.add(Account(user_id=session["user_id"], name=name))
            db.session.commit()
            flash("Account added.")
        return redirect(url_for("transactions"))

    @app.get("/transactions/<int:transaction_id>/attachment")
    @login_required
    def transaction_attachment(transaction_id):
        transaction = Transaction.query.filter_by(
            id=transaction_id, user_id=session["user_id"]
        ).first_or_404()
        if not transaction.attachment_filename:
            return ("Attachment not found", 404)
        return send_from_directory(
            attachment_directory(session["user_id"]), transaction.attachment_filename, as_attachment=True
        )
