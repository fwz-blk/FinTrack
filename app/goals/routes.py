from flask import flash, g, redirect, render_template, request, session, url_for

from ..auth.decorators import login_required
from ..extensions import db
from ..models import Goal, Transaction
from ..services.goals import add_contribution, goal_values
from ..services.presenters import goal_row


def register(app):
    @app.route("/goals", methods=["GET", "POST"])
    @login_required
    def goals():
        if request.method == "POST":
            try:
                values = goal_values(request.form)
            except ValueError as error:
                flash(str(error))
                return redirect(url_for("goals"))
            db.session.add(Goal(user_id=session["user_id"], **values))
            db.session.commit()
            flash("Goal saved.")
            return redirect(url_for("goals"))
        showing_archived = request.args.get("show_archived") == "1"
        query = Goal.query.filter_by(user_id=session["user_id"], archived=showing_archived)
        rows = [goal_row(goal, g.current_user.currency) for goal in query.order_by(Goal.id.desc()).all()]
        transactions = Transaction.query.filter(
            Transaction.user_id == session["user_id"],
            ~Transaction.goal_contribution.has(),
        ).order_by(Transaction.date.desc(), Transaction.id.desc()).limit(50).all() if not showing_archived else []
        return render_template(
            "goals.html", goals=rows, linkable_transactions=transactions,
            showing_archived=showing_archived,
        )

    @app.route("/goals/<int:goal_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_goal(goal_id):
        goal = Goal.query.filter_by(id=goal_id, user_id=session["user_id"]).first_or_404()
        if request.method == "POST":
            try:
                values = goal_values(request.form, existing=goal)
            except ValueError as error:
                flash(str(error))
                return redirect(url_for("edit_goal", goal_id=goal.id))
            for key, value in values.items():
                setattr(goal, key, value)
            db.session.commit()
            flash("Goal updated.")
            return redirect(url_for("goals", show_archived="1" if goal.archived else None))
        return render_template("goal_edit.html", goal=goal)

    @app.post("/goals/<int:goal_id>/contributions")
    @login_required
    def add_goal_contribution(goal_id):
        goal = Goal.query.filter_by(id=goal_id, user_id=session["user_id"]).first_or_404()
        try:
            add_contribution(goal, request.form)
        except ValueError as error:
            flash(str(error))
        else:
            flash("Goal contribution added.")
        return redirect(url_for("goals"))

    @app.post("/goals/<int:goal_id>/archive")
    @login_required
    def archive_goal(goal_id):
        goal = Goal.query.filter_by(id=goal_id, user_id=session["user_id"]).first_or_404()
        goal.archived = not goal.archived
        db.session.commit()
        flash("Goal archive status updated.")
        return redirect(url_for("goals", show_archived="1" if goal.archived else None))

    @app.post("/goals/<int:goal_id>/delete")
    @login_required
    def delete_goal(goal_id):
        goal = Goal.query.filter_by(id=goal_id, user_id=session["user_id"]).first_or_404()
        was_archived = goal.archived
        db.session.delete(goal)
        db.session.commit()
        flash("Goal deleted.")
        return redirect(url_for("goals", show_archived="1" if was_archived else None))
