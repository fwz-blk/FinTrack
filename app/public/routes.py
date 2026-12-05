from flask import flash, g, redirect, render_template, request, session, url_for

from ..auth.decorators import login_required
from ..extensions import db
from ..models import Bill
from ..services.bills import advance_bill, bill_values, save_bill, set_bill_paid
from ..services.finance import account_today, parse_date


def register(app):
    @app.get("/")
    def landing():
        return render_template("landing.html")

    @app.get("/features")
    def features():
        return render_template("features.html")

    @app.get("/about")
    def about():
        return render_template("about.html")

    @app.get("/help")
    def help_page():
        return render_template("info.html", page_title="Help", heading="How can we help?", body="Use the dashboard to review your money, Transactions to manage entries, Budgets for limits, and Goals for savings targets. For account help, email support@fintrack.com.")

    @app.get("/terms")
    def terms():
        return render_template("info.html", page_title="Terms of Service", heading="Terms of Service", body="FinTrack is a student project for personal finance tracking. You are responsible for the accuracy of data you enter and should keep your account credentials private.")

    @app.get("/privacy")
    def privacy():
        return render_template("info.html", page_title="Privacy Policy", heading="Privacy Policy", body="FinTrack stores your account and finance records for your use. Records are scoped to your account and are not shown to other users. You can export, anonymize, or delete your data from Settings.")

    @app.route("/bills", methods=["GET", "POST"])
    @login_required
    def bills():
        if request.method == "POST":
            try:
                save_bill(session["user_id"], bill_values(request.form))
            except ValueError as error:
                flash(str(error))
            else:
                flash("Bill saved.")
            return redirect(url_for("bills"))
        user_id = session["user_id"]
        return render_template(
            "bills.html",
            bills=Bill.query.filter_by(user_id=user_id).order_by(Bill.due_date).all(),
            today=account_today(g.current_user.timezone),
        )

    @app.post("/bills/<int:bill_id>/paid")
    @login_required
    def toggle_bill_paid(bill_id):
        bill = Bill.query.filter_by(id=bill_id, user_id=session["user_id"]).first_or_404()
        try:
            due_date = parse_date(request.form.get("due_date"))
            state = request.form.get("paid")
            if state not in ("true", "false"):
                raise ValueError("Choose paid or unpaid.")
            set_bill_paid(bill, state == "true", due_date)
        except ValueError as error:
            flash(str(error))
        else:
            flash("Bill status updated.")
        return redirect(url_for("bills"))

    @app.post("/bills/<int:bill_id>/advance")
    @login_required
    def advance_paid_bill(bill_id):
        bill = Bill.query.filter_by(id=bill_id, user_id=session["user_id"]).first_or_404()
        try:
            advance_bill(bill, parse_date(request.form.get("due_date")))
        except (ValueError, OverflowError) as error:
            flash(str(error))
        else:
            flash("Next occurrence is ready.")
        return redirect(url_for("bills"))

    @app.post("/bills/<int:bill_id>/delete")
    @login_required
    def delete_bill(bill_id):
        bill = Bill.query.filter_by(id=bill_id, user_id=session["user_id"]).first_or_404()
        db.session.delete(bill)
        db.session.commit()
        flash("Bill deleted.")
        return redirect(url_for("bills"))
