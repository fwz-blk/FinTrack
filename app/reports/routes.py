from flask import Response, abort, g, render_template, request

from ..auth.decorators import login_required
from ..services.finance import account_today, custom_dates
from ..services.reports import build_report, report_csv, report_pdf


def _selected_report():
    filter_name = request.args.get("filter", "current_month")
    try:
        start, end = custom_dates(request.args.get("start"), request.args.get("end"))
        if filter_name == "custom" and start is None:
            raise ValueError("Enter both dates for a custom report.")
    except ValueError as error:
        abort(400, description=str(error))
    user = g.current_user
    return build_report(
        user.id, filter_name, start, end,
        today=account_today(user.timezone), currency=user.currency,
    )


def register(app):
    @app.get("/reports")
    @login_required
    def reports():
        report = _selected_report()
        return render_template("reports.html", **report)

    @app.get("/reports/print")
    @login_required
    def reports_print():
        report = _selected_report()
        return render_template("reports_print.html", **report)

    @app.get("/reports/export.csv")
    @login_required
    def reports_csv():
        report = _selected_report()
        return Response(
            report_csv(report),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=fintrack-report.csv"},
        )

    @app.get("/reports/export.pdf")
    @login_required
    def reports_pdf():
        report = _selected_report()
        return Response(
            report_pdf(report),
            mimetype="application/pdf",
            headers={"Content-Disposition": "attachment; filename=fintrack-report.pdf"},
        )
