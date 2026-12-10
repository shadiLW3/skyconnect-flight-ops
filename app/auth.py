from __future__ import annotations

import functools
import hashlib
import re
import secrets
import sqlite3
from datetime import timedelta
from typing import Any, Callable, Optional

from flask import (
    Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from . import audit
from .db import from_ts, get_db, now_ts, to_ts, transaction, utc_now
from .seed import PASSWORD_METHOD

bp = Blueprint("auth", __name__)

ROLES = ("PASSENGER", "DISPATCHER", "CREW_SCHEDULER")
ROLE_HOME = {
    "PASSENGER": "passenger.trips",
    "DISPATCHER": "dispatch.dashboard",
    "CREW_SCHEDULER": "crew.roster",
}
ROLE_LABEL = {
    "PASSENGER": "Passenger",
    "DISPATCHER": "Dispatcher",
    "CREW_SCHEDULER": "Crew scheduler",
}

PUBLIC_ENDPOINTS = frozenset({"static", "board.flight_board", "board.health", "auth.login"})

GENERIC_FAILURE = "That email and password did not match, or the account is temporarily locked."

MAX_EMAIL_LENGTH = 254
MAX_PASSWORD_LENGTH = 128

_TOUCH_INTERVAL = timedelta(seconds=30)
_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,180}\.[A-Za-z]{2,24}$")

_decoy_hash: Optional[str] = None


def _get_decoy_hash() -> str:
    global _decoy_hash
    if _decoy_hash is None:
        _decoy_hash = generate_password_hash(secrets.token_urlsafe(24), method=PASSWORD_METHOD)
    return _decoy_hash


def _to_sign_in():
    if request.method == "GET":
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
    return redirect(url_for("auth.login"))


def login_required(view: Callable) -> Callable:
    @functools.wraps(view)
    def wrapped(*args: Any, **kwargs: Any):
        if g.user is None:
            return _to_sign_in()
        return view(*args, **kwargs)

    wrapped.required_roles = ROLES
    return wrapped


def role_required(*roles: str) -> Callable:
    unknown = set(roles) - set(ROLES)
    if not roles or unknown:
        raise ValueError(f"role_required needs known roles, got {roles!r}")

    def decorator(view: Callable) -> Callable:
        @functools.wraps(view)
        def wrapped(*args: Any, **kwargs: Any):
            if g.user is None:
                return _to_sign_in()
            if g.user["role"] not in roles:
                audit.record(
                    get_db(), "ACCESS_DENIED", "route", "DENIED", actor=g.user,
                    detail={"path": request.path[:200], "role": g.user["role"], "allowed": sorted(roles)},
                )
                abort(403)
            return view(*args, **kwargs)

        wrapped.required_roles = roles
        return wrapped

    return decorator


def _hash_session_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _end_session(conn: sqlite3.Connection, key_hash: str, reason: str) -> None:
    conn.execute(
        "UPDATE user_session SET ended_at = ?, end_reason = ?"
        " WHERE session_key_hash = ? AND ended_at IS NULL",
        (now_ts(), reason, key_hash),
    )


def session_owner(conn: sqlite3.Connection) -> Optional[sqlite3.Row]:
    key = session.get("sid")
    if not key:
        return None
    return conn.execute(
        """
        SELECT s.last_seen_at, u.user_id, u.email, u.role, u.display_name, u.passenger_id
        FROM user_session AS s
        JOIN app_user AS u ON u.user_id = s.user_id
        WHERE s.session_key_hash = ? AND s.ended_at IS NULL
        """,
        (_hash_session_key(key),),
    ).fetchone()


@bp.before_app_request
def load_user() -> None:
    g.user = None
    g.session_key_hash = None
    if request.endpoint == "static":
        return
    key = session.get("sid")
    if not key:
        return

    conn = get_db()
    key_hash = _hash_session_key(key)
    row = session_owner(conn)
    if row is None:
        session.clear()
        return

    now = utc_now()
    idle_for = now - from_ts(row["last_seen_at"])
    if idle_for > timedelta(minutes=current_app.config["SESSION_IDLE_MINUTES"]):
        with transaction(conn):
            _end_session(conn, key_hash, "IDLE_TIMEOUT")
            audit.record(conn, "SESSION_EXPIRED", "app_user", "SUCCESS", actor=row,
                         entity_id=row["user_id"], detail={"reason": "idle_timeout"})
        session.clear()
        flash("You were signed out after a period of inactivity.", "info")
        return

    g.user = row
    g.session_key_hash = key_hash
    if idle_for > _TOUCH_INTERVAL:
        conn.execute(
            "UPDATE user_session SET last_seen_at = ? WHERE session_key_hash = ?", (to_ts(now), key_hash)
        )


@bp.before_app_request
def deny_by_default():
    endpoint = request.endpoint
    if endpoint is None or endpoint in PUBLIC_ENDPOINTS:
        return None
    view = current_app.view_functions.get(endpoint)
    if getattr(view, "required_roles", None):
        return None
    if g.user is None:
        return _to_sign_in()
    audit.record(
        get_db(), "ACCESS_DENIED", "route", "DENIED", actor=g.user,
        detail={"path": request.path[:200], "role": g.user["role"], "reason": "route_has_no_access_rule"},
    )
    abort(403)


def _start_session(conn: sqlite3.Connection, user: sqlite3.Row) -> None:
    session.clear()
    key = secrets.token_urlsafe(32)
    now = now_ts()
    conn.execute(
        "INSERT INTO user_session (session_key_hash, user_id, created_at, last_seen_at) VALUES (?, ?, ?, ?)",
        (_hash_session_key(key), user["user_id"], now, now),
    )
    session.permanent = True
    session["sid"] = key
    session["csrf"] = secrets.token_urlsafe(32)


def _safe_next(target: str) -> Optional[str]:
    if not target or len(target) > 300:
        return None
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    if any(ord(ch) < 32 for ch in target):
        return None
    return target


def authenticate(conn: sqlite3.Connection, email: str, password: str) -> Optional[sqlite3.Row]:
    max_failures = current_app.config["MAX_FAILED_LOGINS"]
    lock_for = timedelta(minutes=current_app.config["LOCKOUT_MINUTES"])

    account = conn.execute(
        "SELECT user_id, email, role, display_name, passenger_id, password_hash"
        " FROM app_user WHERE email = ?",
        (email,),
    ).fetchone()
    password_ok = check_password_hash(
        account["password_hash"] if account is not None else _get_decoy_hash(), password
    )

    with transaction(conn):
        if account is None:
            audit.record(conn, "LOGIN_FAILED", "app_user", "DENIED", detail={"reason": "unknown_account"})
            return None

        state = conn.execute(
            "SELECT failed_logins, locked_until FROM app_user WHERE user_id = ?", (account["user_id"],)
        ).fetchone()
        now = utc_now()
        if state["locked_until"] and from_ts(state["locked_until"]) > now:
            audit.record(conn, "LOGIN_FAILED", "app_user", "DENIED", actor=account,
                         entity_id=account["user_id"], detail={"reason": "account_locked"})
            return None

        if not password_ok:
            failures = state["failed_logins"] + 1
            audit.record(conn, "LOGIN_FAILED", "app_user", "DENIED", actor=account,
                         entity_id=account["user_id"],
                         detail={"reason": "wrong_password", "consecutive_failures": failures})
            if failures >= max_failures:
                locked_until = to_ts(now + lock_for)
                conn.execute(
                    "UPDATE app_user SET failed_logins = 0, locked_until = ? WHERE user_id = ?",
                    (locked_until, account["user_id"]),
                )
                audit.record(conn, "ACCOUNT_LOCKED", "app_user", "SUCCESS", actor=account,
                             entity_id=account["user_id"], detail={"locked_until": locked_until})
            else:
                conn.execute(
                    "UPDATE app_user SET failed_logins = ? WHERE user_id = ?", (failures, account["user_id"])
                )
            return None

        conn.execute(
            "UPDATE app_user SET failed_logins = 0, locked_until = NULL WHERE user_id = ?",
            (account["user_id"],),
        )
        audit.record(conn, "LOGIN_SUCCESS", "app_user", "SUCCESS", actor=account, entity_id=account["user_id"])
        return account


def _validate_credentials(email: str, password: str) -> Optional[str]:
    if not email:
        return "Enter your email address."
    if len(email) > MAX_EMAIL_LENGTH or not _EMAIL_PATTERN.match(email):
        return "Enter a valid email address, like name@example.com."
    if not password:
        return "Enter your password."
    if len(password) > MAX_PASSWORD_LENGTH:
        return GENERIC_FAILURE
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for(ROLE_HOME[g.user["role"]]))

    next_target = _safe_next(request.values.get("next", "")) or ""
    email = ""
    error = None
    status = 200
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        error = _validate_credentials(email, password)
        if error is not None:
            status = 400
            if not _EMAIL_PATTERN.match(email):
                email = ""
        else:
            user = authenticate(get_db(), email, password)
            if user is not None:
                _start_session(get_db(), user)
                return redirect(next_target or url_for(ROLE_HOME[user["role"]]))
            error = GENERIC_FAILURE
            status = 401
    return render_template("login.html", email=email, error=error, next_target=next_target), status


@bp.post("/logout")
@login_required
def logout():
    conn = get_db()
    with transaction(conn):
        _end_session(conn, g.session_key_hash, "SIGNED_OUT")
        audit.record(conn, "LOGOUT", "app_user", "SUCCESS", actor=g.user, entity_id=g.user["user_id"])
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
