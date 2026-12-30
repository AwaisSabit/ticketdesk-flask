import functools
import secrets

from flask import abort, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import query_one


def hash_password(password):
    return generate_password_hash(password)


def verify_password(user, password):
    return bool(user) and check_password_hash(user["password_hash"], password)


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return query_one("SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,))


def login_user(user):
    session.clear()
    session["user_id"] = user["id"]
    session["display_name"] = user["display_name"]
    session["_csrf_token"] = secrets.token_urlsafe(24)


def logout_user():
    session.clear()


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def check_csrf():
    """Validate the CSRF token on HTML form posts."""
    expected = session.get("_csrf_token", "")
    sent = request.form.get("_csrf_token", "")
    if not expected or not secrets.compare_digest(expected, sent):
        abort(400, "Invalid or missing CSRF token. Please reload and try again.")
