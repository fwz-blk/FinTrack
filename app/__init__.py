import os
from pathlib import Path

from datetime import timedelta

from flask import Flask, g, jsonify, render_template, request
from sqlalchemy import text
from werkzeug.exceptions import HTTPException
from .extensions import csrf, db, limiter, migrate
from .services.finance import account_today, money
from .services.transactions import transaction_choices


def create_app(test_config=None):
    app = Flask(
        __name__,
        instance_relative_config=True,
        static_folder="../static",
        template_folder="templates",
    )
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL",
            "sqlite:///" + str(Path(app.instance_path) / "finance.db"),
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        ENV=os.environ.get("FLASK_ENV", "development"),
        DEBUG=os.environ.get("FLASK_DEBUG", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        SESSION_REFRESH_EACH_REQUEST=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "0") == "1",
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        RATELIMIT_ENABLED=True,
    )
    if os.environ.get("FLASK_ENV") == "production" and app.config["SECRET_KEY"] == "dev-only-change-me":
        raise RuntimeError("SECRET_KEY must be configured in production.")
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
    from .cli import register_commands

    register_commands(app)

    from .auth.routes import register as register_auth
    from .api import register as register_api
    from .budgets.routes import register as register_budgets
    from .dashboard.routes import register as register_dashboard
    from .goals.routes import register as register_goals
    from .public.routes import register as register_public
    from .reports.routes import register as register_reports
    from .settings.routes import register as register_settings
    from .transactions.routes import register as register_transactions

    register_public(app)
    register_auth(app)
    register_api(app)
    register_dashboard(app)
    register_transactions(app)
    register_budgets(app)
    register_goals(app)
    register_reports(app)
    register_settings(app)

    def api_error(error):
        return jsonify({
            "data": None,
            "errors": {"request": error.description},
            "meta": {},
        }), error.code

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/v1/"):
            response, status = api_error(error)
            for name, value in error.get_headers():
                if name.lower() not in {"content-type", "content-length"}:
                    response.headers.add(name, value)
            return response, status
        return error

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/v1/"):
            return api_error(error)
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def forbidden(error):
        if request.path.startswith("/api/v1/"):
            return api_error(error)
        return render_template("errors/403.html"), 403

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        if request.path.startswith("/api/v1/"):
            return api_error(error)
        return render_template("errors/500.html"), 500

    @app.get("/health")
    def health():
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok"})

    @app.context_processor
    def shared_context():
        user = g.get("current_user")
        currency = user.currency if user else "USD"
        return {
            **(transaction_choices(user.id) if user else {}),
            "today": account_today(user.timezone if user else "UTC"),
            "money": lambda amount: money(amount, currency),
            "implemented_pages": {
                "dashboard",
                "transactions",
                "budgets",
                "goals",
                "reports",
                "settings",
                "bills",
            },
            "nav_items": [
                ("dashboard", "◉", "Dashboard"),
                ("transactions", "⇄", "Transactions"),
                ("budgets", "◔", "Budgets"),
                ("goals", "◎", "Goals"),
                ("bills", "⟳", "Bills"),
                ("reports", "⌁", "Reports"),
            ],
        }

    return app


app = create_app()
