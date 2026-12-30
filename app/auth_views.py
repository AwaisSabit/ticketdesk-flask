from flask import Blueprint, flash, redirect, render_template, request, url_for

from .db import query_one
from .security import check_csrf, login_user, logout_user, verify_password

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        check_csrf()
        username = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""
        user = query_one(
            "SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)
        )
        if verify_password(user, password):
            login_user(user)
            flash(f"Welcome back, {user['display_name']}.")
            nxt = request.args.get("next") or ""
            if nxt.startswith("/") and not nxt.startswith("//"):
                return redirect(nxt)
            return redirect(url_for("dashboard.index"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    check_csrf()
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for("auth.login"))
