from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path
from typing import Optional

from flask import Flask

from . import db


def _load_or_create_secret_key(instance_path: str) -> str:
    key_file = Path(instance_path) / "secret_key"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    key_file.write_text(key, encoding="utf-8")
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    return key


def _format_time(value: Optional[str]) -> str:
    if not value:
        return "-"
    return db.from_ts(value).strftime("%d %b %H:%M UTC")


def _format_clock(value: Optional[str]) -> str:
    return db.from_ts(value).strftime("%H:%M") if value else "-"


def _format_day(value: Optional[str]) -> str:
    return db.from_ts(value).strftime("%d %b") if value else ""


def create_app(test_config: Optional[dict] = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.from_mapping(
        DATABASE=os.path.join(app.instance_path, "skyconnect.sqlite3"),
        SECRET_KEY=None,
        INIT_DATABASE=True,
        MAX_FAILED_LOGINS=5,
        LOCKOUT_MINUTES=5,
        SESSION_IDLE_MINUTES=30,
        SESSION_COOKIE_NAME="skyconnect_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SKYCONNECT_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        RESERVATION_MODE=os.environ.get("SKYCONNECT_RESERVATION_MODE", "available"),
        NOTIFICATION_FAILED_CHANNELS=frozenset(
            channel.strip().upper()
            for channel in os.environ.get("SKYCONNECT_FAILED_CHANNELS", "").split(",")
            if channel.strip()
        ),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = _load_or_create_secret_key(app.instance_path)

    db.init_app(app)
    if app.config["INIT_DATABASE"]:
        db.ensure_database(app.config["DATABASE"])
    app.add_template_filter(_format_time, "flight_time")
    app.add_template_filter(_format_clock, "clock")
    app.add_template_filter(_format_day, "day")

    from . import auth, board, crew, dispatch, passenger, security

    security.init_app(app)
    app.jinja_env.globals["ROLE_HOME"] = auth.ROLE_HOME
    app.jinja_env.globals["ROLE_LABEL"] = auth.ROLE_LABEL
    for blueprint in (auth.bp, board.bp, passenger.bp, dispatch.bp, crew.bp):
        app.register_blueprint(blueprint)
    return app
