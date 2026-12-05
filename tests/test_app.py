import io
from datetime import date, timedelta

from app.extensions import db
from app.models import AuditLog, Bill, Budget, Goal, GoalContribution, Transaction, User


def register_user(client, name="Test User", email="test@example.com"):
    return client.post(
        "/register",
        data={
            "name": name,
            "email": email,
            "password": "Password1",
            "confirm_password": "Password1",
        },
    )


def test_public_pages_render(client):
    for path in ("/", "/features", "/about", "/help", "/terms", "/privacy", "/login", "/register"):
        assert client.get(path).status_code == 200
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_protected_pages_redirect_when_logged_out(client):
    for path in ("/dashboard", "/transactions", "/budgets", "/goals", "/reports", "/settings", "/bills"):
        assert client.get(path).status_code == 302


def test_registration_logs_user_in(client, app):
    response = register_user(client)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")
    with app.app_context():
        assert User.query.filter_by(email="test@example.com").one()


def test_user_can_add_transaction(client, app):
    register_user(client)
    response = client.post(
        "/transactions",
        data={
            "transaction_type": "income",
            "amount": "100.00",
            "category": "Salary",
            "account": "Bank",
            "date": "2026-11-14",
        },
    )
    assert response.status_code == 302
    with app.app_context():
        assert db.session.execute(db.select(User)).scalar_one().transactions


def test_transaction_crud_filters_export_and_delete(client, app):
    register_user(client)
    for index in range(11):
        response = client.post(
            "/transactions",
            data={
                "transaction_type": "expense",
                "amount": str(index + 1),
                "category": "Food",
                "account": "Card",
                "date": "2026-11-14",
                "note": f"Groceries {index}",
            },
        )
        assert response.status_code == 302
    response = client.get("/transactions?search=Groceries%2010&min_amount=10")
    assert response.status_code == 200
    assert b"Groceries 10" in response.data
    assert client.get("/transactions?page=2").status_code == 200
    with app.app_context():
        transaction = Transaction.query.order_by(Transaction.id).first()
        transaction_id = transaction.id
    response = client.post(
        f"/transactions/{transaction_id}/edit",
        data={
            "transaction_type": "income",
            "amount": "99.99",
            "category": "Salary",
            "account": "Bank",
            "date": "2026-11-14",
            "note": "Edited",
        },
    )
    assert response.status_code == 302
    response = client.get("/transactions/export")
    assert response.status_code == 200
    assert b"date,type,amount" in response.data
    response = client.post(
        "/transactions/import",
        data={
            "file": (io.BytesIO(b"date,type,amount,category,account,note\n2026-11-13,expense,4.50,Food,Cash,Imported\n"), "transactions.csv")
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    with app.app_context():
        imported = Transaction.query.filter_by(note="Imported").one()
        transaction_ids = [str(imported.id)]
    response = client.post(
        "/transactions/bulk-delete",
        data={"transaction_ids": transaction_ids},
    )
    assert response.status_code == 302
    with app.app_context():
        assert Transaction.query.filter_by(note="Imported").first() is None


def test_transaction_ownership_is_enforced(client, app):
    register_user(client, email="first@example.com")
    client.post(
        "/transactions",
        data={
            "transaction_type": "expense",
            "amount": "10",
            "category": "Food",
            "account": "Cash",
            "date": "2026-11-14",
        },
    )
    with app.app_context():
        transaction_id = Transaction.query.one().id
    client.get("/logout")
    register_user(client, name="Second User", email="second@example.com")
    response = client.post(f"/transactions/{transaction_id}/delete")
    assert response.status_code == 404


def test_budget_spending_is_calculated_and_budget_crud_is_scoped(client, app):
    register_user(client)
    for category, amount in (("Food", "50"), ("Transport", "20")):
        client.post(
            "/transactions",
            data={
                "transaction_type": "expense",
                "amount": amount,
                "category": category,
                "account": "Card",
                "date": date.today().isoformat(),
            },
        )
    response = client.post(
        "/budgets",
        data={
            "name": "Food budget",
            "amount": "100",
            "category": "Food",
            "period": "monthly",
            "warning_threshold": "75",
            "rollover": "on",
        },
    )
    assert response.status_code == 302
    response = client.get("/budgets")
    assert b"$50.00 / $200.00" in response.data
    assert b"25%" in response.data
    with app.app_context():
        budget = Budget.query.one()
        budget_id = budget.id
    response = client.post(
        f"/budgets/{budget_id}/edit",
        data={
            "name": "Updated food budget",
            "amount": "200",
            "category": "Food",
            "period": "weekly",
            "warning_threshold": "80",
        },
    )
    assert response.status_code == 302
    response = client.post(f"/budgets/{budget_id}/delete")
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(Budget, budget_id) is None


def test_goal_progress_contributions_history_and_crud(client, app):
    register_user(client)
    response = client.post(
        "/goals",
        data={
            "name": "Emergency fund",
            "target_amount": "100",
            "saved_amount": "20",
            "deadline": "2027-11-14",
        },
    )
    assert response.status_code == 302
    with app.app_context():
        goal_id = db.session.execute(db.select(Goal)).scalar_one().id
    response = client.post(
        f"/goals/{goal_id}/contributions",
        data={"amount": "30", "date": "2026-11-14", "note": "First deposit"},
    )
    assert response.status_code == 302
    response = client.get("/goals")
    assert b"$50.00 / $100.00" in response.data
    assert b"50%" in response.data
    assert b"First deposit" in response.data
    with app.app_context():
        assert db.session.execute(db.select(GoalContribution)).scalar_one()
    response = client.post(
        f"/goals/{goal_id}/edit",
        data={
            "name": "Updated fund",
            "target_amount": "200",
            "saved_amount": "20",
            "deadline": "2028-11-14",
        },
    )
    assert response.status_code == 302
    response = client.post(f"/goals/{goal_id}/archive")
    assert response.status_code == 302
    assert b"Archived" in client.get("/goals?show_archived=1").data
    response = client.post(f"/goals/{goal_id}/delete")
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(Goal, goal_id) is None


def test_dashboard_uses_real_period_data_and_empty_states(client, app):
    register_user(client)
    client.post(
        "/transactions",
        data={
            "transaction_type": "income",
            "amount": "1000",
            "category": "Salary",
            "account": "Bank",
            "date": date.today().isoformat(),
        },
    )
    client.post(
        "/transactions",
        data={
            "transaction_type": "expense",
            "amount": "250",
            "category": "Food",
            "account": "Card",
            "date": date.today().isoformat(),
        },
    )
    response = client.get("/dashboard?period=this_month")
    assert response.status_code == 200
    assert b"$750.00" in response.data
    assert b"$1,000.00" in response.data
    assert b"Food 100%" in response.data
    assert b"75.0%" in response.data

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    response = client.get(f"/dashboard?start={yesterday}&end={yesterday}")
    assert response.status_code == 200
    assert b"No transactions in this period" in response.data
    assert b"No expense data for this period" in response.data


def test_reports_are_filtered_exportable_printable_and_user_scoped(client, app):
    register_user(client, email="reports@example.com")
    client.post(
        "/transactions",
        data={
            "transaction_type": "income",
            "amount": "500",
            "category": "Salary",
            "account": "Bank",
            "date": date.today().isoformat(),
        },
    )
    client.post(
        "/transactions",
        data={
            "transaction_type": "expense",
            "amount": "125",
            "category": "Food",
            "account": "Card",
            "date": date.today().isoformat(),
        },
    )
    response = client.get("/reports?filter=current_month")
    assert response.status_code == 200
    assert b"<b>Food</b>" in response.data
    assert b"<b>Salary</b>" not in response.data
    assert b"Income $500.00" in response.data
    response = client.get("/reports/export.csv?filter=current_month")
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert b"Food,125.00" in response.data
    response = client.get("/reports/export.pdf?filter=current_month")
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")
    response = client.get("/reports/print?filter=current_month")
    assert response.status_code == 200
    assert b"FinTrack Report" in response.data
    client.get("/logout")
    register_user(client, name="Other User", email="other-reports@example.com")
    response = client.get("/reports?filter=current_month")
    assert response.status_code == 200
    assert b"<b>Food</b>" not in response.data
    assert b"<b>Salary</b>" not in response.data


def test_settings_persist_security_export_and_data_controls(client, app):
    register_user(client, email="settings@example.com")
    response = client.post(
        "/settings",
        data={
            "action": "profile",
            "name": "Updated Name",
            "email": "settings-new@example.com",
            "currency": "EUR",
            "timezone": "Europe/London",
        },
    )
    assert response.status_code == 302
    response = client.post(
        "/settings",
        data={"action": "preferences", "notifications": "on"},
    )
    assert response.status_code == 302
    response = client.post(
        "/settings",
        data={
            "action": "password",
            "current_password": "Password1",
            "new_password": "NewPassword2",
            "confirm_password": "NewPassword2",
        },
    )
    assert response.status_code == 302
    client.get("/logout")
    response = client.post(
        "/login",
        data={"email": "settings-new@example.com", "password": "NewPassword2"},
    )
    assert response.status_code == 302
    response = client.get("/settings")
    assert b"Updated Name" in response.data
    assert b"Europe/London" in response.data
    response = client.get("/settings/export")
    assert response.status_code == 200
    assert response.mimetype == "application/json"
    assert b"settings-new@example.com" in response.data
    with app.app_context():
        assert {log.action for log in AuditLog.query.all()} >= {
            "account_created",
            "login",
            "profile_updated",
            "preferences_updated",
            "password_changed",
            "account_exported",
        }

    response = client.post(
        "/settings",
        data={"action": "anonymize", "confirmation": "ANONYMIZE"},
    )
    assert response.status_code == 302
    with app.app_context():
        user = User.query.one()
        assert user.name == "Deleted User"
        assert user.email.endswith("@example.invalid")
        assert user.transactions == []


def test_settings_can_permanently_delete_account(client, app):
    register_user(client, email="delete-settings@example.com")
    with app.app_context():
        user_id = User.query.one().id
    response = client.post(
        "/settings",
        data={"action": "delete", "confirmation": "DELETE"},
    )
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(User, user_id) is None
    assert client.get("/settings").status_code == 302


def test_bill_payments_are_explicit_repeatable_and_keep_the_recurrence_anchor(client, app):
    register_user(client, email="bills@example.com")
    due = "2026-01-31"
    assert client.post("/bills", data={
        "name": "Rent", "amount": "800", "due_date": due,
        "recurrence": "monthly", "category": "Housing", "account": "Bank",
    }).status_code == 302
    assert b"Overdue" in client.get("/bills").data
    for page in ("/dashboard", "/reports", "/api/v1/bills"):
        assert client.get(page).status_code == 200
    with app.app_context():
        bill_id = Bill.query.one().id
        assert Transaction.query.count() == 0

    payment = f"/bills/{bill_id}/paid"
    for _ in range(2):
        assert client.post(payment, data={"due_date": due, "paid": "true"}).status_code == 302
    with app.app_context():
        assert Bill.query.one().paid
        assert Transaction.query.one().bill_id == bill_id

    detail = f"/api/v1/bills/{bill_id}"
    assert client.put(detail, json={"paid": False}).json["data"]["paid"] is False
    assert client.get("/api/v1/transactions").json["data"] == []
    assert client.put(detail, json={"paid": True}).json["data"]["paid"] is True
    assert client.post(f"{detail}/advance", json={"due_date": due}).json["data"]["due_date"] == "2026-02-28"
    assert client.post(f"{detail}/advance", json={"due_date": due}).status_code == 422
    assert client.put(detail, json={"paid": True}).json["data"]["paid"] is True
    assert client.post(f"{detail}/advance", json={"due_date": "2026-02-28"}).json["data"]["due_date"] == "2026-03-31"
    assert client.delete(detail).status_code == 200
    items = client.get("/api/v1/transactions").json["data"]
    assert len(items) == 2 and all(item["bill_id"] is None for item in items)


def test_yearly_bill_retains_leap_day_anchor():
    from app.services.bills import next_due_date

    assert next_due_date(date(2024, 2, 29), "yearly", 29) == date(2025, 2, 28)
    assert next_due_date(date(2027, 2, 28), "yearly", 29) == date(2028, 2, 29)


def test_v1_api_is_json_authenticated_and_user_scoped(client, app):
    register_user(client, email="api-one@example.com")
    response = client.post(
        "/api/v1/transactions",
        json={
            "type": "expense",
            "amount": "12.50",
            "category": "Food",
            "account": "Card",
            "date": "2026-11-14",
        },
    )
    assert response.status_code == 201
    assert response.json["data"]["amount"] == "12.50"
    response = client.get("/api/v1/dashboard")
    assert response.status_code == 200
    assert response.json["errors"] == {}
    client.get("/logout")
    register_user(client, email="api-two@example.com")
    response = client.get("/api/v1/transactions")
    assert response.status_code == 200
    assert response.json["data"] == []
    response = client.get("/api/v1/transactions/1")
    assert response.status_code == 404
    client.get("/logout")
    response = client.get("/api/v1/transactions")
    assert response.status_code == 401


def test_finance_rules_agree_across_forms_api_and_exports(client, monkeypatch):
    from datetime import datetime, timezone

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 31, 20, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr("app.services.finance.datetime", FixedDatetime)
    register_user(client, email="finance-rules@example.com")
    assert client.patch("/api/v1/settings", json={"currency": "INR", "timezone": "Asia/Kolkata"}).status_code == 200

    payload = {"amount": "250.10", "date": "2027-01-31", "category": "Food", "account": "Bank"}
    for amount in ("NaN", "Infinity", "250.101", "100000000.00"):
        fields = {**payload, "amount": amount}
        assert client.post("/api/v1/transactions", json={**fields, "type": "expense"}).status_code == 422
        assert client.post("/transactions", data={**fields, "transaction_type": "expense"}).status_code == 302
    assert client.get("/api/v1/transactions").json["data"] == []

    assert client.post("/transactions", data={**payload, "transaction_type": "expense"}).status_code == 302
    dashboard = client.get("/api/v1/dashboard").json["data"]
    report = client.get("/api/v1/reports").json["data"]
    assert dashboard["totals"]["expenses"] == "₹250.10"
    assert (report["start"], report["end"]) == ("2027-01-01", "2027-01-31")
    assert report["monthly"][0]["expenses"] == report["expenses"] == "250.10"
    assert report["savings"] == "-250.10"
    assert report["transaction_count"] == 1
    assert dashboard["monthly_data"][0]["expenses"] == 250.10
    assert dashboard["category_data"][0]["bar_percent"] == 100
    for path in ("/dashboard", "/reports", "/reports/print", "/transactions"):
        assert "₹250.10" in client.get(path).get_data(as_text=True)
    report_csv = client.get("/reports/export.csv").data
    assert b"Currency,INR" in report_csv
    assert b"Expenses,250.10" in report_csv
    assert b"Savings,-250.10" in report_csv
    assert b"250.10,Food,Bank,,False,INR" in client.get("/transactions/export").data
    for path in ("/dashboard", "/reports"):
        assert client.get(f"{path}?start=2027-01-01").status_code == 400
        assert client.get(f"/api/v1{path}?start=2027-01-01").status_code == 422


def test_transaction_csv_round_trip_and_shared_choices(client, app):
    register_user(client)
    fields = {
        "transaction_type": "expense", "amount": "15.25", "date": date.today().isoformat(),
        "category": "Groceries", "account": "Checking", "note": "Weekly shop", "recurring": "on",
    }
    assert client.post("/transactions", data=fields).status_code == 302
    filtered = "/transactions?search=Weekly&min_amount=15"
    transaction = client.get(f"/api/v1{filtered}").json["data"][0]
    item_id = transaction["id"]
    assert transaction["recurring"] is True
    assert b'Weekly shop' in client.get(filtered).data
    assert client.get(f"/api/v1{filtered}&max_amount=10").status_code == 422

    dashboard = client.get("/dashboard").get_data(as_text=True)
    assert '<datalist id="modal-category-options"><option value="Groceries">' in dashboard
    assert '<datalist id="modal-account-options"><option value="Checking">' in dashboard
    assert client.post(f"/transactions/{item_id}/edit", data={**fields, "note": ""}).status_code == 302
    detail = f"/api/v1/transactions/{item_id}"
    assert client.get(detail).json["data"]["note"] is None
    assert client.put(detail, json={"amount": "20", "category": " "}).status_code == 422
    assert client.get(detail).json["data"]["amount"] == "15.25"

    export = client.get("/transactions/export?min_amount=15").data
    assert b",True,USD" in export
    response = client.post(
        "/transactions/bulk-delete",
        data={"transaction_ids": [str(item_id), str(item_id), "missing", "9999"]},
        follow_redirects=True,
    )
    assert b"1 transaction(s) deleted" in response.data
    for _ in range(2):
        assert client.post(
            "/transactions/import",
            data={"file": (io.BytesIO(export), "transactions.csv")},
        ).status_code == 302
    items = client.get("/api/v1/transactions").json["data"]
    assert len(items) == 1
    assert items[0]["recurring"] is True


def test_transaction_receipts_are_isolated_and_cleaned_up(client, app, tmp_path, monkeypatch):
    from werkzeug.datastructures import FileStorage

    upload_root = tmp_path / "receipts"
    app.config["TRANSACTION_UPLOAD_ROOT"] = upload_root
    register_user(client)
    fields = {
        "transaction_type": "expense", "amount": "10", "date": date.today().isoformat(),
        "category": "Food", "account": "Bank",
    }
    for content in (b"receipt one", b"receipt two"):
        assert client.post(
            "/transactions", data={**fields, "attachment": (io.BytesIO(content), "receipt.pdf")}
        ).status_code == 302
    second, first = client.get("/api/v1/transactions").json["data"]
    first_url = f"/transactions/{first['id']}/attachment"
    second_url = f"/transactions/{second['id']}/attachment"
    assert client.get(first_url).data == b"receipt one"
    assert client.get(second_url).data == b"receipt two"
    files = set(upload_root.glob("*/*"))
    assert len(files) == 2

    def failed_upload(self, destination):
        destination.write_bytes(b"partial")
        raise OSError("simulated upload failure")

    with monkeypatch.context() as patch:
        patch.setattr(FileStorage, "save", failed_upload)
        response = client.post(
            f"/transactions/{first['id']}/edit",
            data={**fields, "amount": "20", "attachment": (io.BytesIO(b"replacement"), "receipt.pdf")},
            follow_redirects=True,
        )
        assert b"Your transaction was not changed." in response.data
    assert set(upload_root.glob("*/*")) == files
    assert client.get(first_url).data == b"receipt one"
    assert client.get(f"/api/v1/transactions/{first['id']}").json["data"]["amount"] == "10.00"

    client.post(
        f"/transactions/{first['id']}/edit",
        data={**fields, "attachment": (io.BytesIO(b"replacement"), "receipt.pdf")},
    )
    assert len(set(upload_root.glob("*/*")) & files) == 1
    assert client.get(first_url).data == b"replacement"
    client.post(f"/transactions/{first['id']}/edit", data={**fields, "remove_receipt": "on"})
    assert client.get(first_url).status_code == 404
    assert client.delete(f"/api/v1/transactions/{second['id']}").status_code == 200
    assert list(upload_root.glob("*/*")) == []


def test_budget_report_rollover_matches_current_budget(client, app):
    from app.services.finance import period_bounds

    register_user(client)
    start, end = period_bounds("monthly", date.today())
    previous = start - timedelta(days=1)
    for amount, when in (("40", previous), ("120", start)):
        assert client.post("/api/v1/transactions", json={
            "type": "expense", "amount": amount, "date": when.isoformat(),
            "category": "Food", "account": "Bank",
        }).status_code == 201
    budget = client.post("/api/v1/budgets", json={
        "name": "Food limit", "category": "Food", "amount": "100",
        "rollover": True, "warning_threshold": 70,
    }).json["data"]
    assert budget["spent"] == "120.00"
    assert budget["effective_limit"] == "160.00"
    assert budget["percent"] == 75
    for path in ("/dashboard", "/budgets", f"/reports?start={start}&end={end}"):
        assert b"$120.00 / $160.00" in client.get(path).data


def test_goal_links_do_not_duplicate_transactions_and_survive_deletion(client, app):
    register_user(client)
    when = date.today().isoformat()
    transaction = client.post("/api/v1/transactions", json={
        "type": "expense", "amount": "80", "date": when,
        "category": "Savings", "account": "Bank",
    }).json["data"]
    goal = client.post("/api/v1/goals", json={"name": "Reserve", "target_amount": "200"}).json["data"]
    link = {"transaction_id": transaction["id"], "amount": "50", "date": when}
    path = f"/api/v1/goals/{goal['id']}/contributions"
    assert b"--goal-progress: 0%" in client.get("/goals").data
    assert client.post(path, json=link).status_code == 201
    assert b'--goal-progress: 25%" role="meter"' in client.get("/goals").data
    assert client.post(path, json=link).status_code == 422
    detail = f"/api/v1/transactions/{transaction['id']}"
    assert client.put(detail, json={"amount": "40"}).status_code == 422
    assert client.get("/api/v1/dashboard").json["data"]["totals"]["expenses"] == "$80.00"
    for page in ("/goals", "/dashboard"):
        assert b"$50.00 / $200.00" in client.get(page).data
    assert client.delete(detail).status_code == 200
    with app.app_context():
        contribution = GoalContribution.query.one()
        assert contribution.transaction_id is None
        assert str(contribution.amount) == "50.00"


def test_account_preferences_exports_and_session_revocation(client, app, tmp_path):
    app.config["TRANSACTION_UPLOAD_ROOT"] = tmp_path / "receipts"
    register_user(client, email="account@example.com")
    other_session = app.test_client()
    assert other_session.post("/login", data={
        "email": "account@example.com", "password": "Password1",
    }).status_code == 302

    today = date.today().isoformat()
    assert client.post("/api/v1/bills", json={
        "name": "Internet", "category": "Utilities", "account": "Bank",
        "due_date": today, "amount": "25",
    }).status_code == 201
    assert client.post("/transactions", data={
        "transaction_type": "expense", "amount": "20", "date": today,
        "category": "Food", "account": "Bank", "attachment": (io.BytesIO(b"receipt"), "receipt.pdf"),
    }).status_code == 302
    assert client.post("/api/v1/budgets", json={
        "name": "Food", "category": "Food", "amount": "10",
    }).status_code == 201
    goal = client.post("/api/v1/goals", json={"name": "Reserve", "target_amount": "500"}).json["data"]
    assert client.post(f"/api/v1/goals/{goal['id']}/contributions", json={
        "amount": "30", "date": today,
    }).status_code == 201

    assert b"Upcoming bills" in client.get("/dashboard").data
    assert client.get("/api/v1/dashboard").json["data"]["budget_warnings"]
    result = client.patch("/api/v1/settings", json={
        "email": "updated@example.com", "preferences": {"budget_alerts": False, "notifications": False},
    })
    assert result.status_code == 200
    assert other_session.get("/api/v1/settings").status_code == 401
    assert b"Upcoming bills" not in client.get("/dashboard").data
    assert client.get("/api/v1/dashboard").json["data"]["budget_warnings"] == []
    assert b"Over budget" in client.get("/budgets").data
    export = client.get("/settings/export").json
    assert export["bills"][0]["name"] == "Internet"
    assert export["transactions"][0]["has_receipt"] is True
    assert export["goals"][0]["contributions"][0]["amount"] == "30.00"

    assert client.post("/settings", data={"action": "anonymize", "confirmation": "ANONYMIZE"}).status_code == 302
    assert client.get("/api/v1/settings").status_code == 401
    assert not list(app.config["TRANSACTION_UPLOAD_ROOT"].glob("*/*"))
    with app.app_context():
        assert Bill.query.count() == GoalContribution.query.count() == Transaction.query.count() == 0


def test_local_password_reset_link_is_single_use_and_revokes_sessions(client, app):
    import re

    register_user(client, email="reset@example.com")
    recovery = app.test_client()
    response = recovery.post("/forgot-password", data={"email": "reset@example.com"})
    link = re.search(r'href="(/reset-password/[^"]+)">Open local reset link', response.get_data(as_text=True))[1]
    assert recovery.get(link).status_code == 200
    assert recovery.post(link, data={
        "password": "NewPassword2", "confirm_password": "NewPassword2",
    }).location == "/login"
    assert recovery.get(link).location == "/forgot-password"
    assert client.get("/api/v1/settings").status_code == 401


def test_api_contract_and_csrf_errors_use_json(client, app):
    import re

    register_user(client)
    app.config["WTF_CSRF_ENABLED"] = True
    assert client.get("/api/docs").status_code == 200
    spec = client.get("/api/openapi.yaml")
    assert spec.status_code == 200
    assert b"/bills/{id}/advance:" in spec.data
    assert client.get("/api/v1/not-a-route").json["errors"]
    wrong_method = client.get("/api/v1/bills/1/advance")
    assert wrong_method.status_code == 405
    assert "POST" in wrong_method.headers["Allow"]
    assert wrong_method.json["errors"]
    payload = {"name": "Groceries", "amount": "150"}
    missing = client.post("/api/v1/budgets", json=payload)
    assert missing.status_code == 400 and missing.json["errors"]
    dashboard = client.get("/dashboard").get_data(as_text=True)
    csrf_token = re.search(r'name="csrf_token" value="([^"]+)"', dashboard)[1]
    response = client.post("/api/v1/budgets", json=payload, headers={"X-CSRFToken": csrf_token})
    assert response.status_code == 201
    assert client.get(f"/api/v1/budgets/{response.json['data']['id']}").json == response.json


def test_demo_seeds_work_on_empty_database_and_can_be_rerun(app):
    runner = app.test_cli_runner()
    for command in ("seed-demo", "seed-demo-secondary"):
        for _ in range(2):
            result = runner.invoke(args=[command])
            assert result.exit_code == 0, result.exception
    with app.app_context():
        assert User.query.count() == 2
        assert Transaction.query.count() == 20
        assert GoalContribution.query.count() == 3


def test_workspace_transaction_dialog_uses_shared_multipart_creation(client):
    import re

    register_user(client)
    for page in ("/dashboard", "/transactions", "/budgets", "/goals", "/bills", "/reports", "/settings"):
        html = client.get(page).get_data(as_text=True)
        assert html.count('<dialog id="transaction-dialog"') == 1
        assert 'enctype="multipart/form-data" action="/transactions"' in html

    csrf_token = re.search(r'name="csrf_token" value="([^"]+)"', html)[1]
    headers = {"Accept": "application/json"}
    fields = {
        "csrf_token": csrf_token, "transaction_type": "income", "amount": "12.00",
        "category": "Salary", "account": "Bank", "date": date.today().isoformat(),
    }
    rejected = client.post("/transactions", headers=headers, data={**fields, "category": " "})
    assert rejected.status_code == 422 and rejected.json["error"]
    assert client.get("/api/v1/transactions").json["data"] == []
    accepted = client.post("/transactions", headers=headers, data=fields)
    assert accepted.status_code == 201
    assert client.get("/api/v1/transactions").json["data"][0]["type"] == "income"
    assert b"Transaction added." in client.get("/settings").data
