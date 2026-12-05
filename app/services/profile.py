from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import User
from .audit import record_action
from .finance import preferences_values


def profile_identity(name, email):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        raise ValueError("Enter a name of up to 120 characters.")
    if not isinstance(email, str):
        raise ValueError("Enter a valid email address.")
    email = email.strip().lower()
    if len(email) > 255 or email.count("@") != 1 or any(character.isspace() for character in email):
        raise ValueError("Enter a valid email address.")
    local, domain = email.split("@")
    if not local or not domain or "." not in domain:
        raise ValueError("Enter a valid email address.")
    return name.strip(), email


def update_profile(user, data):
    if not hasattr(data, "get"):
        raise ValueError("Enter a profile object.")
    name, email = profile_identity(data.get("name", user.name), data.get("email", user.email))
    if "currency" in data or "timezone" in data:
        currency, timezone = preferences_values(
            data.get("currency", user.currency), data.get("timezone", user.timezone),
        )
    else:
        currency, timezone = user.currency, user.timezone
    avatar = data.get("avatar_url", user.avatar_url)
    if avatar is not None and not isinstance(avatar, str):
        raise ValueError("Enter a valid avatar URL.")
    avatar = (avatar or "").strip() or None
    if avatar:
        parsed = urlsplit(avatar)
        if len(avatar) > 500 or parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Enter a valid HTTP or HTTPS avatar URL.")

    preferences = dict(user.preferences or {})
    if "preferences" in data:
        supplied = data["preferences"]
        if not isinstance(supplied, dict) or any(
            key not in ("notifications", "budget_alerts") or not isinstance(value, bool)
            for key, value in supplied.items()
        ):
            raise ValueError("Use true or false for notifications and budget alerts.")
        preferences.update(supplied)

    if email != user.email:
        user.email_verified = False
        user.reset_token_version += 1
    user.name, user.email, user.currency, user.timezone = name, email, currency, timezone
    user.avatar_url = avatar
    user.preferences = preferences
    if set(data) - {"preferences", "action", "csrf_token"}:
        record_action(user.id, "profile_updated")
    if "preferences" in data:
        record_action(user.id, "preferences_updated")
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError("That email is already in use.") from None


def profile_data(user):
    return {
        "name": user.name, "email": user.email, "currency": user.currency,
        "timezone": user.timezone, "avatar_url": user.avatar_url,
        "email_verified": user.email_verified, "preferences": user.preferences or {},
    }
