import functools
import re
import hashlib
import hmac
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, g, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from .db import get_db, record_audit

bp = Blueprint("auth", __name__, url_prefix="/auth")

ROLES = ["Admin", "Manager", "Developer", "Tester"]


def login_required(view):
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(**kwargs)
    return wrapped


def roles_required(*allowed_roles):
    def decorator(view):
        @functools.wraps(view)
        def wrapped(**kwargs):
            if g.user is None:
                return redirect(url_for("auth.login"))
            if g.user["role"] not in allowed_roles:
                flash("You don't have permission to access that.", "danger")
                return redirect(url_for("dashboard.home"))
            return view(**kwargs)
        return wrapped
    return decorator


@bp.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        # Public self-registration must never grant elevated privileges.
        role = "Tester"
        db = get_db()
        error = None

        if not username or not email or not password:
            error = "Username, email, and password are required."
        elif len(username) > 80 or not re.fullmatch(r"[A-Za-z0-9_.-]{3,80}", username):
            error = "Username must be 3–80 characters and use letters, numbers, dot, underscore or hyphen."
        elif len(email) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            error = "Enter a valid email address."
        elif len(password) < 12:
            error = "Password must contain at least 12 characters."
        elif db.execute("SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (username,)).fetchone():
            error = "That username is already taken."
        elif db.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (email,)).fetchone():
            error = "That email is already registered."

        if error is None:
            db.execute(
                "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
                (username, email, generate_password_hash(password), role),
            )
            db.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))
        flash(error, "danger")

    return render_template("auth/register.html", roles=ROLES)


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        error = None
        username_key = username.casefold()[:255]
        remote = request.remote_addr or "unknown"
        remote_key = hmac.new(current_app.config["SECRET_KEY"].encode(), remote.encode(), hashlib.sha256).hexdigest()
        cutoff = (datetime.utcnow() - timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
        db.execute("DELETE FROM login_attempts WHERE attempted_at < ?", (cutoff,))
        user_attempts = db.execute(
            "SELECT COUNT(*) AS n FROM login_attempts WHERE username_key = ? AND remote_key = ? AND attempted_at >= ?",
            (username_key, remote_key, cutoff),
        ).fetchone()["n"]
        ip_attempts = db.execute(
            "SELECT COUNT(*) AS n FROM login_attempts WHERE remote_key = ? AND attempted_at >= ?",
            (remote_key, cutoff),
        ).fetchone()["n"]
        if user_attempts >= 8 or ip_attempts >= 30:
            error = "Too many sign-in attempts. Please wait 15 minutes and try again."
            db.commit()
            user = None
        else:
            user = db.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username,)).fetchone()
            if user is None or not check_password_hash(user["password_hash"], password):
                db.execute("INSERT INTO login_attempts (username_key, remote_key) VALUES (?, ?)",
                           (username_key, remote_key))
                db.commit()
                error = "Incorrect username or password."
            else:
                db.execute("DELETE FROM login_attempts WHERE username_key = ? AND remote_key = ?",
                           (username_key, remote_key))
                db.commit()

        if error is None:
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            return redirect(url_for("dashboard.home"))
        flash(error, "danger")

    return render_template("auth/login.html")


@bp.route("/logout", methods=("POST",))
@login_required
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/users")
@roles_required("Admin")
def manage_users():
    db = get_db()
    users = db.execute("SELECT id, username, email, role, created_at FROM users ORDER BY created_at DESC").fetchall()
    return render_template("auth/users.html", users=users, roles=ROLES)


@bp.route("/users/<int:user_id>/role", methods=("POST",))
@roles_required("Admin")
def change_role(user_id):
    role = request.form.get("role")
    if role not in ROLES:
        flash("Invalid role.", "danger")
        return redirect(url_for("auth.manage_users"))
    db = get_db()
    target = db.execute("SELECT id, role FROM users WHERE id = ?", (user_id,)).fetchone()
    if target is None:
        flash("User not found.", "danger")
    elif target["role"] == "Admin" and role != "Admin":
        admins = db.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'Admin'").fetchone()["n"]
        if admins <= 1:
            flash("The last administrator cannot be demoted.", "danger")
        else:
            db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
            record_audit(db, g.user["id"], "user", user_id, "role_changed", {"from": target["role"], "to": role})
            db.commit()
            flash("Role updated.", "success")
    else:
        db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
        record_audit(db, g.user["id"], "user", user_id, "role_changed", {"from": target["role"], "to": role})
        db.commit()
        flash("Role updated.", "success")
    return redirect(url_for("auth.manage_users"))


@bp.route("/audit")
@roles_required("Admin")
def audit_log():
    db = get_db()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = 100
    rows = db.execute(
        """SELECT a.*, u.username AS actor_name FROM audit_log a
           LEFT JOIN users u ON u.id = a.actor_user_id
           ORDER BY a.created_at DESC, a.id DESC LIMIT ? OFFSET ?""",
        (per_page, (page - 1) * per_page),
    ).fetchall()
    total = db.execute("SELECT COUNT(*) AS n FROM audit_log").fetchone()["n"]
    return render_template("auth/audit.html", rows=rows, page=page, has_next=page * per_page < total)
