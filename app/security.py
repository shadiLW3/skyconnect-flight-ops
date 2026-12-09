"""Cross-cutting web protections: CSRF tokens, response headers, error pages."""
from __future__ import annotations

import hmac
import secrets

from flask import Flask, abort, current_app, g, render_template, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.serving import WSGIRequestHandler

from . import audit, auth
from .db import get_db

_STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}

_ERROR_TEXT = {
    400: ("That request could not be processed",
          "The page may have been open too long. Go back, reload it and try again."),
    401: ("Sign in required", "Sign in to continue."),
    403: ("You do not have access to this page",
          "Your account's role does not include it. The attempt has been recorded."),
    404: ("Page not found", "We could not find what you were looking for."),
    405: ("That action is not available here", "Use the buttons and links on the page instead."),
    413: ("That request was too large", "Shorten what you entered and try again."),
    500: ("Something went wrong on our side",
          "Nothing was changed. The problem has been logged; please try again."),
}


def csrf_token() -> str:
    """The session's anti-forgery token, created on first use. Every form
    carries it and every state-changing request must send it back."""
    token = session.get("csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf"] = token
    return token


def _check_csrf() -> None:
    if request.method not in _STATE_CHANGING:
        return
    expected = session.get("csrf", "")
    sent = request.form.get("csrf_token", "")
    if not expected or not sent or not sent.isascii() or not hmac.compare_digest(sent, expected):
        # A refused request is security evidence. The token itself is never
        # written down, only whether one was sent. This check runs before the
        # caller is identified, so look up whose session it was for the record.
        conn = get_db()
        audit.record(
            conn, "CSRF_REJECTED", "route", "DENIED", actor=auth.session_owner(conn),
            detail={"path": request.path[:200], "method": request.method,
                    "reason": "token_missing" if not sent else "token_mismatch"},
        )
        abort(400)


def _set_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'self'",
    )
    if request.is_secure or current_app.config["SESSION_COOKIE_SECURE"]:
        # Only meaningful over HTTPS: tell the browser never to fall back to http.
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    # Signed-in pages and the sign-in form must not be kept by the browser
    # or any shared cache.
    if g.get("user") is not None or session.get("sid") or request.endpoint in ("auth.login", "auth.logout"):
        response.headers["Cache-Control"] = "no-store"
    return response


class QuietRequestHandler(WSGIRequestHandler):
    """The built-in server normally announces "Werkzeug/x.y Python/x.y" in
    every response's Server header. That tells an attacker exactly which
    versions to look up, so run.py serves with this handler instead."""

    def version_string(self) -> str:
        return "SkyConnect"


def _render_error(code: int):
    title, message = _ERROR_TEXT.get(code, _ERROR_TEXT[500])
    return render_template("error.html", code=code, title=title, message=message), code


def _http_error(error: HTTPException):
    return _render_error(error.code or 500)


def _unexpected_error(error: Exception):
    if isinstance(error, HTTPException):
        return _render_error(error.code or 500)
    # Full detail goes to the server log only; the user never sees a trace.
    current_app.logger.exception("Unhandled error on %s %s", request.method, request.path)
    return _render_error(500)


def init_app(app: Flask) -> None:
    app.before_request(_check_csrf)
    app.after_request(_set_headers)
    app.jinja_env.globals["csrf_token"] = csrf_token
    for code in (400, 401, 403, 404, 405, 413):
        app.register_error_handler(code, _http_error)
    app.register_error_handler(Exception, _unexpected_error)
