"""Stage 2 checks: sign-in, lockout, sessions, role-based access, web protections."""
import json
import re
from datetime import timedelta

import pytest

from app import auth, db, seed

PASSENGER = ("avery.collins@example.com", seed.DEMO_PASSENGER_PASSWORD)
OTHER_PASSENGER = ("jordan.blake@example.com", seed.DEMO_PASSENGER_PASSWORD)
DISPATCHER = (seed.DEMO_STAFF[0][1], seed.DEMO_STAFF[0][2])
SCHEDULER = (seed.DEMO_STAFF[1][1], seed.DEMO_STAFF[1][2])

_TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')


def csrf(client, path="/login"):
    page = client.get(path).get_data(as_text=True)
    return _TOKEN.search(page).group(1)


def sign_in(client, email, password, **extra):
    data = {"email": email, "password": password, "csrf_token": csrf(client)}
    data.update(extra)
    return client.post("/login", data=data)


def sign_out(client):
    token = csrf(client, "/")
    return client.post("/logout", data={"csrf_token": token})


def audit_rows(conn, action):
    return conn.execute(
        "SELECT actor_label, outcome, detail FROM audit_log WHERE action = ? ORDER BY audit_id", (action,)
    ).fetchall()


def make_sessions_idle(conn, minutes):
    """Pretend every live session was last used ``minutes`` ago."""
    conn.execute("UPDATE user_session SET last_seen_at = ? WHERE ended_at IS NULL",
                 (db.to_ts(db.utc_now() - timedelta(minutes=minutes)),))


def account(conn, email):
    return conn.execute(
        "SELECT failed_logins, locked_until FROM app_user WHERE email = ?", (email,)
    ).fetchone()


# ------------------------------------------------------------------ sign-in

@pytest.mark.parametrize("credentials, home, heading", [
    (PASSENGER, "/trips", "My trips"),
    (DISPATCHER, "/ops", "Operations dashboard"),
    (SCHEDULER, "/crew", "Crew roster"),
])
def test_each_role_signs_in_and_lands_on_its_own_workspace(client, conn, credentials, home, heading):
    response = sign_in(client, *credentials)
    assert response.status_code == 302
    assert response.headers["Location"] == home
    page = client.get(home)
    assert page.status_code == 200
    assert heading in page.get_data(as_text=True)
    assert audit_rows(conn, "LOGIN_SUCCESS")[-1]["actor_label"] == credentials[0]


def test_email_is_matched_without_regard_to_case_or_surrounding_spaces(client):
    response = sign_in(client, "  Avery.Collins@Example.com ", PASSENGER[1])
    assert response.status_code == 302


def test_wrong_password_is_refused_counted_and_audited(client, conn):
    response = sign_in(client, PASSENGER[0], "not-the-password")
    assert response.status_code == 401
    assert auth.GENERIC_FAILURE in response.get_data(as_text=True)
    assert client.get("/trips").status_code == 302  # still signed out
    assert account(conn, PASSENGER[0])["failed_logins"] == 1
    last = audit_rows(conn, "LOGIN_FAILED")[-1]
    assert last["outcome"] == "DENIED"
    assert json.loads(last["detail"])["reason"] == "wrong_password"


def test_unknown_email_gets_the_same_answer_as_a_wrong_password(client, conn):
    wrong = sign_in(client, PASSENGER[0], "not-the-password")
    unknown = sign_in(client, "nobody.here@example.com", "not-the-password")
    assert unknown.status_code == wrong.status_code == 401
    assert auth.GENERIC_FAILURE in unknown.get_data(as_text=True)
    strip = lambda r: _TOKEN.sub("", r.get_data(as_text=True)).replace(PASSENGER[0], "").replace(
        "nobody.here@example.com", "")
    assert strip(unknown) == strip(wrong)
    assert json.loads(audit_rows(conn, "LOGIN_FAILED")[-1]["detail"]) == {"reason": "unknown_account"}


def test_passwords_never_reach_the_audit_trail_or_the_page(client, conn):
    secret = "Sup3r-Secret-Attempt!"
    response = sign_in(client, PASSENGER[0], secret)
    assert secret not in response.get_data(as_text=True)
    for row in conn.execute("SELECT detail, actor_label FROM audit_log"):
        assert secret not in row["detail"] and secret not in row["actor_label"]


@pytest.mark.parametrize("email, password, message", [
    ("", "x", "Enter your email address."),
    ("not-an-email", "x", "Enter a valid email address"),
    ("avery.collins@example.com", "", "Enter your password."),
])
def test_malformed_sign_in_input_is_rejected_before_any_lookup(client, conn, email, password, message):
    before = len(audit_rows(conn, "LOGIN_FAILED"))
    response = sign_in(client, email, password)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert len(audit_rows(conn, "LOGIN_FAILED")) == before


def test_sql_injection_in_the_email_field_does_not_sign_anyone_in(client, conn):
    for attempt in ("' OR '1'='1' --", "avery.collins@example.com' --", "x@example.com'; DROP TABLE app_user; --"):
        response = sign_in(client, attempt, "anything")
        assert response.status_code in (400, 401)
        assert client.get("/trips").status_code == 302
    assert conn.execute("SELECT COUNT(*) FROM app_user").fetchone()[0] == 7


def test_markup_typed_into_the_email_field_is_never_reflected(client):
    response = sign_in(client, '"><script>alert(1)</script>@example.com', "x")
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "<script>alert(1)</script>" not in page


def test_an_overlong_password_is_refused_without_being_checked(client, conn):
    response = sign_in(client, PASSENGER[0], "x" * (auth.MAX_PASSWORD_LENGTH + 1))
    assert response.status_code == 400
    assert account(conn, PASSENGER[0])["failed_logins"] == 0


# ------------------------------------------------------------------ lockout

def test_account_locks_after_repeated_failures_and_unlocks_after_the_wait(app, client, conn):
    limit = app.config["MAX_FAILED_LOGINS"]
    for _ in range(limit):
        assert sign_in(client, PASSENGER[0], "wrong").status_code == 401
    state = account(conn, PASSENGER[0])
    assert state["locked_until"] is not None
    assert len(audit_rows(conn, "ACCOUNT_LOCKED")) == 1

    # While locked, even the right password is refused, with the same message.
    locked = sign_in(client, *PASSENGER)
    assert locked.status_code == 401
    assert auth.GENERIC_FAILURE in locked.get_data(as_text=True)
    assert json.loads(audit_rows(conn, "LOGIN_FAILED")[-1]["detail"])["reason"] == "account_locked"

    # Once the lock has expired the right password works and the counters reset.
    conn.execute("UPDATE app_user SET locked_until = ? WHERE email = ?",
                 (db.to_ts(db.utc_now() - timedelta(seconds=1)), PASSENGER[0]))
    assert sign_in(client, *PASSENGER).status_code == 302
    state = account(conn, PASSENGER[0])
    assert state["failed_logins"] == 0 and state["locked_until"] is None


def test_a_successful_sign_in_clears_earlier_failures(client, conn):
    sign_in(client, PASSENGER[0], "wrong")
    sign_in(client, PASSENGER[0], "wrong")
    assert account(conn, PASSENGER[0])["failed_logins"] == 2
    assert sign_in(client, *PASSENGER).status_code == 302
    assert account(conn, PASSENGER[0])["failed_logins"] == 0


def test_locking_one_account_does_not_affect_another(app, client):
    for _ in range(app.config["MAX_FAILED_LOGINS"]):
        sign_in(client, PASSENGER[0], "wrong")
    assert sign_in(client, *OTHER_PASSENGER).status_code == 302


# ----------------------------------------------------------------- sessions

def test_protected_pages_send_signed_out_visitors_to_sign_in(client):
    for path in ("/trips", "/ops", "/crew"):
        response = client.get(path)
        assert response.status_code == 302
        assert response.headers["Location"].startswith("/login?next=")


def test_sign_in_returns_the_user_to_the_page_they_asked_for(client):
    response = sign_in(client, *PASSENGER, next="/trips")
    assert response.headers["Location"] == "/trips"


@pytest.mark.parametrize("target", [
    "https://evil.example/steal", "//evil.example", "/\\evil.example", "javascript:alert(1)", "trips",
])
def test_sign_in_never_redirects_to_another_site(client, target):
    response = sign_in(client, *PASSENGER, next=target)
    assert response.status_code == 302
    assert response.headers["Location"] == "/trips"


def test_sign_out_ends_the_session_and_is_audited(client, conn):
    sign_in(client, *PASSENGER)
    assert client.get("/trips").status_code == 200
    response = sign_out(client)
    assert response.status_code == 302
    assert client.get("/trips").status_code == 302
    assert audit_rows(conn, "LOGOUT")[-1]["actor_label"] == PASSENGER[0]


def test_sign_out_cannot_be_triggered_by_a_link(client):
    sign_in(client, *PASSENGER)
    assert client.get("/logout").status_code == 405
    assert client.get("/trips").status_code == 200


def test_signing_out_after_the_session_expired_does_not_lead_to_an_error_page(app, client, conn):
    """Regression: the sign-out button used to send an expired session to
    /login?next=/logout, and signing in again then landed on a 405 page."""
    sign_in(client, *PASSENGER)
    token = csrf(client, "/")
    make_sessions_idle(conn, app.config["SESSION_IDLE_MINUTES"] + 1)
    response = client.post("/logout", data={"csrf_token": token})
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"
    again = sign_in(client, *PASSENGER)
    assert again.headers["Location"] == "/trips"
    assert client.get("/trips").status_code == 200


def test_session_expires_after_the_idle_limit(app, client, conn):
    sign_in(client, *PASSENGER)
    make_sessions_idle(conn, app.config["SESSION_IDLE_MINUTES"] + 1)
    response = client.get("/trips")
    assert response.status_code == 302
    assert "inactivity" in client.get("/login").get_data(as_text=True)


def test_an_idle_timeout_is_recorded_against_the_session(app, client, conn):
    sign_in(client, *PASSENGER)
    make_sessions_idle(conn, app.config["SESSION_IDLE_MINUTES"] + 1)
    client.get("/trips")
    row = conn.execute("SELECT ended_at, end_reason FROM user_session").fetchone()
    assert row["ended_at"] is not None and row["end_reason"] == "IDLE_TIMEOUT"


def test_a_session_stays_alive_while_it_is_being_used(app, client, conn):
    sign_in(client, *PASSENGER)
    make_sessions_idle(conn, app.config["SESSION_IDLE_MINUTES"] - 1)
    assert client.get("/trips").status_code == 200
    # That request refreshed the session, so it is not about to expire.
    last_seen = conn.execute("SELECT last_seen_at FROM user_session").fetchone()[0]
    assert db.utc_now() - db.from_ts(last_seen) < timedelta(minutes=1)


def test_a_copied_session_cookie_stops_working_after_sign_out(client, conn):
    """Regression: sessions used to live only in the cookie, so a saved copy
    of it still worked after the user had signed out."""
    sign_in(client, *PASSENGER)
    stolen = client.get_cookie("skyconnect_session").value
    assert client.get("/trips").status_code == 200
    sign_out(client)

    client.set_cookie("skyconnect_session", stolen)
    assert client.get("/trips").status_code == 302
    row = conn.execute("SELECT ended_at, end_reason FROM user_session").fetchone()
    assert row["ended_at"] is not None and row["end_reason"] == "SIGNED_OUT"


def test_the_database_never_stores_a_usable_session_key(client, conn):
    sign_in(client, *PASSENGER)
    with client.session_transaction() as session:
        key = session["sid"]
    stored = [row[0] for row in conn.execute("SELECT session_key_hash FROM user_session")]
    assert key not in stored and len(stored) == 1 and len(stored[0]) == 64


def test_signing_in_replaces_the_anti_forgery_token(client):
    before = csrf(client)
    client.post("/login", data={"email": PASSENGER[0], "password": PASSENGER[1], "csrf_token": before})
    after = csrf(client, "/")
    assert after != before


def test_session_cookie_is_hidden_from_scripts_and_cross_site_posts(client):
    response = sign_in(client, *PASSENGER)
    cookie = next(h for h in response.headers.getlist("Set-Cookie") if h.startswith("skyconnect_session="))
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_a_tampered_session_cookie_is_ignored(client):
    sign_in(client, *PASSENGER)
    cookie = client.get_cookie("skyconnect_session")
    forged = cookie.value[:-4] + ("AAAA" if not cookie.value.endswith("AAAA") else "BBBB")
    client.set_cookie("skyconnect_session", forged)
    assert client.get("/trips").status_code == 302


# ----------------------------------------------------------- authorization

@pytest.mark.parametrize("credentials, forbidden", [
    (PASSENGER, ["/ops", "/crew"]),
    (DISPATCHER, ["/trips", "/crew"]),
    (SCHEDULER, ["/trips", "/ops"]),
])
def test_each_role_is_refused_the_other_roles_pages(client, conn, credentials, forbidden):
    sign_in(client, *credentials)
    for path in forbidden:
        response = client.get(path)
        assert response.status_code == 403
        assert "do not have access" in response.get_data(as_text=True)
    denied = audit_rows(conn, "ACCESS_DENIED")
    assert len(denied) == len(forbidden)
    assert all(row["actor_label"] == credentials[0] for row in denied)


def test_passenger_sees_only_their_own_bookings(client, conn):
    sign_in(client, *PASSENGER)
    page = client.get("/trips").get_data(as_text=True)
    mine = conn.execute(
        "SELECT b.booking_id, b.external_booking_ref FROM booking_reference b"
        " JOIN passenger p ON p.passenger_id = b.passenger_id WHERE p.email = ?", (PASSENGER[0],)
    ).fetchall()
    assert len(mine) == 1 and mine[0]["external_booking_ref"] in page
    others = conn.execute(
        "SELECT b.external_booking_ref FROM booking_reference b"
        " JOIN passenger p ON p.passenger_id = b.passenger_id WHERE p.email <> ?", (PASSENGER[0],)
    ).fetchall()
    assert not any(row["external_booking_ref"] in page for row in others)
    assert client.get(f"/trips/{mine[0]['booking_id']}").status_code == 200


def test_another_passengers_booking_looks_like_it_does_not_exist(client, conn):
    theirs = conn.execute(
        "SELECT b.booking_id, b.external_booking_ref FROM booking_reference b"
        " JOIN passenger p ON p.passenger_id = b.passenger_id WHERE p.email = ?", (OTHER_PASSENGER[0],)
    ).fetchone()
    sign_in(client, *PASSENGER)
    response = client.get(f"/trips/{theirs['booking_id']}")
    missing = client.get("/trips/00000000-0000-4000-8000-000000000000")
    assert response.status_code == missing.status_code == 404
    assert theirs["external_booking_ref"] not in response.get_data(as_text=True)
    denied = audit_rows(conn, "ACCESS_DENIED")
    assert len(denied) == 1 and json.loads(denied[0]["detail"]) == {"reason": "not_the_owner"}


def test_a_malformed_booking_id_is_a_plain_not_found(client):
    sign_in(client, *PASSENGER)
    for bad in ("1", "abc", "1 OR 1=1", "../ops"):
        assert client.get(f"/trips/{bad}").status_code == 404


def test_every_route_is_either_deliberately_public_or_role_protected(app):
    public = {"static", "board.flight_board", "board.health", "auth.login"}
    unprotected = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint in public:
            continue
        view = app.view_functions[rule.endpoint]
        if not getattr(view, "required_roles", None):
            unprotected.append(rule.endpoint)
    assert unprotected == []


# ------------------------------------------------------------ web defences

def test_a_post_without_the_anti_forgery_token_is_rejected(client, conn):
    client.get("/login")
    response = client.post("/login", data={"email": PASSENGER[0], "password": PASSENGER[1]})
    assert response.status_code == 400
    assert client.get("/trips").status_code == 302
    wrong = client.post("/login", data={"email": PASSENGER[0], "password": PASSENGER[1], "csrf_token": "guess"})
    assert wrong.status_code == 400
    assert audit_rows(conn, "LOGIN_SUCCESS") == []


def test_security_headers_are_set_and_signed_in_pages_are_not_cached(client):
    public = client.get("/")
    assert public.headers["X-Content-Type-Options"] == "nosniff"
    assert public.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in public.headers["Content-Security-Policy"]
    sign_in(client, *PASSENGER)
    assert client.get("/trips").headers["Cache-Control"] == "no-store"


def test_error_pages_are_friendly_and_show_no_internals(client):
    response = client.get("/no-such-page")
    page = response.get_data(as_text=True)
    assert response.status_code == 404
    assert "Page not found" in page and "Traceback" not in page and "werkzeug" not in page.lower()


def test_an_unexpected_failure_shows_a_generic_page_not_a_stack_trace(app, client):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/__boom")
    def boom():
        raise RuntimeError("secret internal detail")

    boom.required_roles = ("DISPATCHER",)
    response = client.get("/__boom")
    page = response.get_data(as_text=True)
    assert response.status_code == 500
    assert "Something went wrong" in page
    assert "secret internal detail" not in page and "Traceback" not in page


def test_an_oversized_request_is_refused(client):
    token = csrf(client)
    response = client.post("/login", data={"email": "a@example.com", "password": "x" * 100_000, "csrf_token": token})
    assert response.status_code == 413


def test_public_flight_board_still_works_signed_out_and_offers_sign_in(client):
    page = client.get("/").get_data(as_text=True)
    assert "SC101" in page and "Sign in" in page
