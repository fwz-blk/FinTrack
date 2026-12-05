from flask import abort, g, render_template, request

from ..auth.decorators import login_required
from ..services.bills import generate_due_transactions, upcoming_bills
from ..services.dashboard import calculate_dashboard
from ..services.finance import account_today, custom_dates


def register(app):
    @app.get("/dashboard")
    @login_required
    def dashboard():
        try:
            start, end = custom_dates(request.args.get("start"), request.args.get("end"))
        except ValueError as error:
            abort(400, description=str(error))
        user = g.current_user
        today = account_today(user.timezone)
        generate_due_transactions(user.id, today)
        dashboard = calculate_dashboard(
            user.id,
            currency=user.currency,
            period=request.args.get("period", "this_month"),
            start=start,
            end=end,
            today=today,
        )
        return render_template(
            "dashboard.html",
            **dashboard,
            upcoming_bills=upcoming_bills(user.id, today),
            selected_period=dashboard["period"],
            start_value=start.isoformat() if start else "",
            end_value=end.isoformat() if end else "",
        )
