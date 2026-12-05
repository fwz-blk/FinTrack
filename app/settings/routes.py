import json
from secrets import token_urlsafe
from shutil import rmtree
from datetime import datetime, timezone

from flask import Response, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth.decorators import login_required
from ..auth.security import password_error, refresh_login
from ..extensions import db
from ..services.audit import record_action
from ..services.profile import profile_data, update_profile
from ..services.transactions import attachment_directory


def _account_export(user):
    return {
        "profile": profile_data(user),
        "transactions": [
            {
                "id": item.id, "date": item.date.isoformat(), "type": item.transaction_type,
                "amount": str(item.amount), "category": item.category, "account": item.account,
                "note": item.note, "recurring": item.recurring, "bill_id": item.bill_id,
                "has_receipt": bool(item.attachment_filename),
            }
            for item in user.transactions
        ],
        "budgets": [
            {
                "name": item.name, "amount": str(item.amount), "category": item.category,
                "period": item.period, "warning_threshold": item.warning_threshold,
                "rollover": item.rollover,
            }
            for item in user.budgets
        ],
        "goals": [
            {
                "name": item.name, "target_amount": str(item.target_amount),
                "saved_amount": str(item.saved_amount), "archived": item.archived,
                "deadline": item.deadline.isoformat() if item.deadline else None,
                "contributions": [
                    {
                        "amount": str(entry.amount), "date": entry.date.isoformat(),
                        "note": entry.note, "transaction_id": entry.transaction_id,
                    }
                    for entry in item.contributions
                ],
            }
            for item in user.goals
        ],
        "bills": [
            {
                "id": item.id, "name": item.name, "amount": str(item.amount),
                "due_date": item.due_date.isoformat(), "recurrence": item.recurrence,
                "category": item.category, "account": item.account, "paid": item.paid,
                "anchor_day": item.anchor_day,
            }
            for item in user.bills
        ],
        "categories": sorted(item.name for item in user.categories),
        "accounts": sorted(item.name for item in user.accounts),
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }


def _clear_receipts(user_id):
    try:
        rmtree(attachment_directory(user_id))
    except FileNotFoundError:
        pass
    except OSError:
        current_app.logger.exception("Could not remove account receipts")
        flash("Account data was removed, but the receipt files need administrator cleanup.")


def register(app):
    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        user = g.current_user
        if request.method == "POST":
            action = request.form.get("action", "profile")
            if action == "profile":
                try:
                    update_profile(user, request.form)
                except ValueError as error:
                    flash(str(error))
                else:
                    refresh_login(user)
                    flash("Profile saved.")
            elif action == "password":
                current = request.form.get("current_password", "")
                new_password = request.form.get("new_password", "")
                if not check_password_hash(user.password_hash, current):
                    flash("Current password is incorrect.")
                elif message := password_error(new_password):
                    flash(message)
                elif new_password != request.form.get("confirm_password", ""):
                    flash("Passwords do not match.")
                else:
                    user.password_hash = generate_password_hash(new_password)
                    user.reset_token_version += 1
                    refresh_login(user)
                    record_action(user.id, "password_changed")
                    flash("Password changed.")
            elif action == "preferences":
                update_profile(user, {"preferences": {
                    "notifications": request.form.get("notifications") == "on",
                    "budget_alerts": request.form.get("budget_alerts") == "on",
                }})
                flash("Preferences saved.")
            elif action == "anonymize":
                if request.form.get("confirmation") != "ANONYMIZE":
                    flash("Type ANONYMIZE to remove your financial data.")
                else:
                    user_id = user.id
                    user.name = "Deleted User"
                    user.email = f"deleted-{user_id}-{token_urlsafe(12)}@example.invalid"
                    user.avatar_url = None
                    user.email_verified = False
                    user.preferences = {}
                    user.password_hash = generate_password_hash(token_urlsafe(32))
                    user.reset_token_version += 1
                    user.goal_contributions.clear()
                    user.transactions.clear()
                    user.budgets.clear()
                    user.goals.clear()
                    user.bills.clear()
                    user.categories.clear()
                    user.accounts.clear()
                    user.audit_logs.clear()
                    db.session.commit()
                    session.clear()
                    flash("Your financial data was removed and your account was anonymized.")
                    _clear_receipts(user_id)
                    return redirect(url_for("landing"))
            elif action == "delete":
                if request.form.get("confirmation") != "DELETE":
                    flash("Type DELETE to permanently delete your account.")
                else:
                    user_id = user.id
                    db.session.delete(user)
                    db.session.commit()
                    session.clear()
                    _clear_receipts(user_id)
                    return redirect(url_for("landing"))
            db.session.commit()
            return redirect(url_for("settings", tab=action if action in {"profile", "password", "preferences"} else "profile"))
        return render_template(
            "settings.html",
            user=user,
            active_tab=request.args.get("tab", "profile"),
            preferences=user.preferences or {},
        )

    @app.get("/settings/export")
    @login_required
    def settings_export():
        user = g.current_user
        record_action(user.id, "account_exported")
        db.session.commit()
        return Response(
            json.dumps(_account_export(user), indent=2),
            mimetype="application/json",
            headers={"Content-Disposition": "attachment; filename=fintrack-account.json"},
        )
