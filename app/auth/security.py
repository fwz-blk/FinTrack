from datetime import timedelta
from hmac import compare_digest, digest

from flask import current_app, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer


def password_error(password):
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not any(character.isupper() for character in password):
        return "Password must include an uppercase letter."
    if not any(character.islower() for character in password):
        return "Password must include a lowercase letter."
    if not any(character.isdigit() for character in password):
        return "Password must include a number."
    return None


def auth_stamp(user):
    return digest(
        current_app.config["SECRET_KEY"].encode(),
        f"{user.id}:{user.reset_token_version}:{user.password_hash}".encode(),
        "sha256",
    ).hex()


def stamp_matches(user, stamp):
    return isinstance(stamp, str) and compare_digest(auth_stamp(user), stamp)


def refresh_login(user):
    session["user_id"] = user.id
    session["user_name"] = user.name
    session["auth_stamp"] = auth_stamp(user)


def make_token(purpose, user):
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=purpose)
    return serializer.dumps({"user_id": user.id, "stamp": auth_stamp(user)})


def read_token(purpose, token, max_age=timedelta(hours=1).total_seconds()):
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=purpose)
    try:
        payload = serializer.loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(payload, dict) or type(payload.get("user_id")) is not int:
        return None
    return payload
