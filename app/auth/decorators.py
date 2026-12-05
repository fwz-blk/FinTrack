from functools import wraps

from flask import g, redirect, session, url_for

from ..extensions import db
from ..models import User
from .security import stamp_matches


def load_current_user():
    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if type(user_id) is int else None
    if user_id is not None and (user is None or not stamp_matches(user, session.get("auth_stamp"))):
        session.clear()
        user = None
    g.current_user = user
    return user


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if load_current_user() is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view
