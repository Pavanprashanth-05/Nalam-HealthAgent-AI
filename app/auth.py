"""Authentication (reused from the Smart Health Checker, now with hashed passwords + CSRF + throttling)."""
from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from .extensions import db
from .models import User, purge_expired, utcnow
from .security import limiter, valid_email, valid_password

bp = Blueprint("auth", __name__)


def _client_key() -> str:
    return request.remote_addr or "unknown"


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.assistant"))
    if request.method == "POST":
        if not limiter.allow(f"login:{_client_key()}", current_app.config["LOGIN_ATTEMPTS_PER_10_MIN"], 600):
            flash("Too many sign-in attempts. Please wait a few minutes.", "error")
            return render_template("auth.html", mode="login"), 429
        email = (request.form.get("email") or "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(request.form.get("password") or ""):
            login_user(user)
            purge_expired()
            return redirect(url_for("main.assistant"))
        flash("Email or password is not correct.", "error")
    return render_template("auth.html", mode="login")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if not current_app.config["ALLOW_REGISTRATION"]:
        flash("Registration is closed on this server.", "error")
        return redirect(url_for("auth.login"))
    if current_user.is_authenticated:
        return redirect(url_for("main.assistant"))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        pw = request.form.get("password") or ""
        if not valid_email(email):
            flash("Enter a valid email address.", "error")
        elif not valid_password(pw):
            flash("Choose a password of at least 8 characters.", "error")
        elif not request.form.get("consent"):
            flash("Please confirm that you understand how this app works.", "error")
        elif User.query.filter_by(email=email).first():
            flash("That email is already registered. Try signing in.", "error")
        else:
            user = User(email=email, consent_at=utcnow())
            user.set_password(pw)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(url_for("main.assistant"))
    return render_template("auth.html", mode="register")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
