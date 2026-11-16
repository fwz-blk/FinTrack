from datetime import date, timedelta
from decimal import Decimal

import click
from werkzeug.security import generate_password_hash

from .extensions import db
from .models import Bill, Budget, Goal, GoalContribution, Transaction, User


def register_commands(app):
    @app.cli.command("seed-demo")
    def seed_demo():
        """Create a demo account with representative finance data."""
        demo_password = "DemoFinance2026!"
        user = User.query.filter_by(email="demo@fintrack.local").first()
        if user is None:
            user = User(
                name="Demo User",
                email="demo@fintrack.local",
                password_hash=generate_password_hash(demo_password),
            )
            db.session.add(user)
            db.session.flush()
        user.password_hash = generate_password_hash(demo_password)
        user.email_verified = True
        today = date.today()
        if len(user.transactions) < 10:
            db.session.add_all(
                [
                    Transaction(
                        user_id=user.id,
                        transaction_type="income",
                        amount=Decimal("3200.00"),
                        category="Salary",
                        account="Bank",
                        date=today,
                        note="Monthly salary",
                    ),
                    Transaction(
                        user_id=user.id,
                        transaction_type="expense",
                        amount=Decimal("850.00"),
                        category="Rent",
                        account="Bank",
                        date=today.replace(day=1),
                        note="Monthly rent",
                    ),
                    Transaction(
                        user_id=user.id,
                        transaction_type="expense",
                        amount=Decimal("180.50"),
                        category="Food",
                        account="Card",
                        date=today - timedelta(days=2),
                        note="Groceries",
                    ),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("65.00"), category="Transport", account="Card", date=today - timedelta(days=4), note="Metro and taxi"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("42.00"), category="Subscriptions", account="Card", date=today - timedelta(days=7), note="Streaming services"),
                    Transaction(user_id=user.id, transaction_type="income", amount=Decimal("450.00"), category="Freelance", account="Savings", date=today - timedelta(days=12), note="Design project"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("120.00"), category="Shopping", account="Card", date=today - timedelta(days=15), note="Household supplies"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("75.00"), category="Food", account="Card", date=today - timedelta(days=18), note="Dinner with friends"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("35.00"), category="Health", account="Bank", date=today - timedelta(days=22), note="Pharmacy"),
                    Transaction(user_id=user.id, transaction_type="income", amount=Decimal("300.00"), category="Bonus", account="Bank", date=today - timedelta(days=25), note="Performance bonus"),
                ]
            )
        if not user.budgets:
            db.session.add(
                Budget(
                    user_id=user.id,
                    name="Food",
                    amount=Decimal("400.00"),
                    spent=Decimal("180.50"),
                )
            )
        if not user.goals:
            goal = Goal(
                    user_id=user.id,
                    name="Emergency fund",
                    target_amount=Decimal("5000.00"),
                    saved_amount=Decimal("1800.00"),
                    deadline=today.replace(year=today.year + 1),
                )
            db.session.add(goal)
            db.session.flush()
        if not GoalContribution.query.filter_by(user_id=user.id).first():
            goal = user.goals[0]
            db.session.add(GoalContribution(user_id=user.id, goal_id=goal.id, amount=Decimal("350.00"), date=today - timedelta(days=10), note="Automatic savings transfer"))
        if not user.bills:
            db.session.add_all(
                [
                    Bill(user_id=user.id, name="Internet", amount=Decimal("60.00"), due_date=today + timedelta(days=5), recurrence="monthly", category="Bills", account="Bank"),
                    Bill(user_id=user.id, name="Gym membership", amount=Decimal("35.00"), due_date=today + timedelta(days=12), recurrence="monthly", category="Health", account="Card"),
                ]
            )
        db.session.commit()
        click.echo(f"Demo account ready: demo@fintrack.local / {demo_password}")

    @app.cli.command("seed-demo-secondary")
    def seed_demo_secondary():
        """Create a second demo account with a different finance profile."""
        demo_password = "DemoPlanner2026!"
        email = "planner@fintrack.local"
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(
                name="Alex Morgan",
                email=email,
                password_hash=generate_password_hash(demo_password),
            )
            db.session.add(user)
            db.session.flush()
        user.password_hash = generate_password_hash(demo_password)
        user.email_verified = True
        today = date.today()
        if len(user.transactions) < 10:
            db.session.add_all(
                [
                    Transaction(user_id=user.id, transaction_type="income", amount=Decimal("4800.00"), category="Salary", account="Checking", date=today, note="Monthly salary"),
                    Transaction(user_id=user.id, transaction_type="income", amount=Decimal("600.00"), category="Freelance", account="Savings", date=today - timedelta(days=4), note="Consulting work"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("1450.00"), category="Rent", account="Checking", date=today.replace(day=1), note="Apartment rent"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("520.00"), category="Food", account="Card", date=today - timedelta(days=2), note="Groceries and meals"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("210.00"), category="Transport", account="Card", date=today - timedelta(days=6), note="Fuel and transit"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("95.00"), category="Utilities", account="Checking", date=today - timedelta(days=8), note="Electricity bill"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("140.00"), category="Shopping", account="Card", date=today - timedelta(days=11), note="Winter clothing"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("80.00"), category="Health", account="Checking", date=today - timedelta(days=16), note="Medical appointment"),
                    Transaction(user_id=user.id, transaction_type="expense", amount=Decimal("55.00"), category="Subscriptions", account="Card", date=today - timedelta(days=20), note="Software subscriptions"),
                    Transaction(user_id=user.id, transaction_type="income", amount=Decimal("250.00"), category="Cashback", account="Card", date=today - timedelta(days=24), note="Card cashback"),
                ]
            )
        if not user.budgets:
            db.session.add_all(
                [
                    Budget(user_id=user.id, name="Monthly essentials", amount=Decimal("2200.00"), spent=Decimal("2075.00"), category="All"),
                    Budget(user_id=user.id, name="Food and dining", amount=Decimal("650.00"), spent=Decimal("520.00"), category="Food"),
                ]
            )
        if not user.goals:
            emergency = Goal(
                user_id=user.id,
                name="Emergency reserve",
                target_amount=Decimal("10000.00"),
                saved_amount=Decimal("4200.00"),
                deadline=today.replace(year=today.year + 2),
            )
            vacation = Goal(
                user_id=user.id,
                name="Summer trip",
                target_amount=Decimal("2500.00"),
                saved_amount=Decimal("900.00"),
                deadline=today.replace(year=today.year + 1, month=6, day=1),
            )
            db.session.add_all([emergency, vacation])
            db.session.flush()
        else:
            emergency, vacation = user.goals[0], user.goals[1]
        if not GoalContribution.query.filter_by(user_id=user.id).first():
            db.session.add_all(
                [
                    GoalContribution(user_id=user.id, goal_id=emergency.id, amount=Decimal("500.00"), date=today - timedelta(days=14), note="Monthly emergency savings"),
                    GoalContribution(user_id=user.id, goal_id=vacation.id, amount=Decimal("150.00"), date=today - timedelta(days=7), note="Travel savings"),
                ]
            )
        if not user.bills:
            db.session.add_all(
                [
                    Bill(user_id=user.id, name="Electricity", amount=Decimal("95.00"), due_date=today + timedelta(days=3), recurrence="monthly", category="Utilities", account="Checking"),
                    Bill(user_id=user.id, name="Cloud storage", amount=Decimal("12.00"), due_date=today + timedelta(days=8), recurrence="monthly", category="Subscriptions", account="Card"),
                    Bill(user_id=user.id, name="Car insurance", amount=Decimal("180.00"), due_date=today + timedelta(days=20), recurrence="monthly", category="Transport", account="Checking"),
                ]
            )
        db.session.commit()
        click.echo(f"Secondary demo account ready: {email} / {demo_password}")
