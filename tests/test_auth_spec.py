"""Stage 2 review: sign-in, sessions and role-based access, line by line.

Sections follow the specification: roles and default deny, passwords,
lockout, sessions, forged requests, booking ownership, audit, web
protections. Tests that already covered a line stay in test_auth.py; this
file holds the ones the review added.
"""
import ast
import http.client
import io
import json
import re
import sqlite3
import threading
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from werkzeug.datastructures import MultiDict
from werkzeug.serving import make_server

from app import auth, create_app, db, seed, security
from test_auth import (
    DISPATCHER, OTHER_PASSENGER, PASSENGER, SCHEDULER, account, audit_rows, csrf, make_sessions_idle,
    sign_in, sign_out,
)

ROOT = Path(__file__).resolve().parents[1]
ACCOUNTS = {"PASSENGER": PASSENGER, "DISPATCHER": DISPATCHER, "CREW_SCHEDULER": SCHEDULER}
SECURITY_HEADERS = ("X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Content-Security-Policy")
INTERNALS = ("Traceback", "werkzeug", "flask", "sqlite", "File \"", ".py")


def signed_in(app, role):
    client = app.test_client()
    assert sign_in(client, *ACCOUNTS[role]).status_code == 302
    return client


def booking_of(conn, email):
    return conn.execute(
        "SELECT b.booking_id, b.flight_id, b.booking_status, b.version FROM booking_reference b"
        " JOIN passenger p USING (passenger_id) WHERE p.email = ?", (email,)).fetchone()


def protected_rules(app):
    return sorted((rule for rule in app.url_map.iter_rules() if rule.endpoint not in auth.PUBLIC_ENDPOINTS),
                  key=lambda rule: rule.rule)


def path_for(rule, conn):
    """A real address for a route: ids that exist, so a refusal is about
    access and not about a missing record."""
    values = {
        "booking_id": booking_of(conn, PASSENGER[0])["booking_id"],
        "flight_id": seed.stable_id("flight", "SC101"),
        "alert_id": str(uuid.uuid4()),
    }
    return rule.build({name: values[name] for name in rule.arguments})[1]


def call(client, rule, path, token=None, **fields):
    if "POST" in rule.methods and rule.endpoint != "auth.login":
        data = dict(fields)
        if token is not None:
            data["csrf_token"] = token
        return client.post(path, data=data)
    return client.get(path)


def business_state(conn):
    """Everything a forged or refused request must leave alone."""
    tables = ("flight", "booking_reference", "ext_seat_inventory", "rebooking", "crew_assignment",
              "notification", "operational_event", "ops_alert", "app_user")
    state = {table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY 1")] for table in tables}
    state["live_sessions"] = conn.execute("SELECT COUNT(*) FROM user_session WHERE ended_at IS NULL").fetchone()[0]
    return state


# ============================================ 1. roles and default deny

def test_every_protected_route_admits_exactly_the_roles_it_names(app, conn):
    """The whole access matrix, built from the routes themselves: every
    protected route x every role, plus a signed-out visitor."""
    rules = protected_rules(app)
    assert len(rules) >= 9
    checked = 0
    for rule in rules:
        allowed = set(app.view_functions[rule.endpoint].required_roles)
        path = path_for(rule, conn)

        visitor = app.test_client()
        response = call(visitor, rule, path, token=csrf(visitor))
        assert response.status_code == 302 and response.headers["Location"].startswith("/login"), rule.rule

        for role in auth.ROLES:
            client = signed_in(app, role)
            response = call(client, rule, path, token=csrf(client, "/"))
            if role in allowed:
                assert response.status_code in (200, 302, 303, 404), (rule.rule, role)
                if rule.endpoint != "auth.logout":
                    assert not response.headers.get("Location", "").startswith("/login"), (rule.rule, role)
            else:
                assert response.status_code == 403, (rule.rule, role)
                assert "do not have access" in response.get_data(as_text=True)
            checked += 1
    assert checked == len(rules) * 3
    refused = sum(3 - len(app.view_functions[rule.endpoint].required_roles) for rule in rules)
    assert len(audit_rows(conn, "ACCESS_DENIED")) == refused


def test_a_route_added_without_an_access_rule_is_closed_to_everyone(app, conn):
    """Default deny at run time, not only in a test: forgetting the decorator
    on a new view must not publish it."""
    reached = []

    @app.route("/__no-rule", methods=["GET", "POST"])
    def no_rule():
        reached.append(True)
        return "internal report"

    visitor = app.test_client()
    response = visitor.get("/__no-rule")
    assert response.status_code == 302 and response.headers["Location"] == "/login?next=/__no-rule"
    for role in auth.ROLES:
        client = signed_in(app, role)
        for response in (client.get("/__no-rule"),
                         client.post("/__no-rule", data={"csrf_token": csrf(client, "/")})):
            assert response.status_code == 403
            assert "internal report" not in response.get_data(as_text=True)
    assert reached == []
    denied = [json.loads(row["detail"]) for row in audit_rows(conn, "ACCESS_DENIED")]
    assert len(denied) == 6 and {entry["reason"] for entry in denied} == {"route_has_no_access_rule"}


def test_the_public_pages_are_exactly_these_four(app):
    assert auth.PUBLIC_ENDPOINTS == {"static", "board.flight_board", "board.health", "auth.login"}
    assert auth.PUBLIC_ENDPOINTS <= {rule.endpoint for rule in app.url_map.iter_rules()}


@pytest.mark.parametrize("roles", [(), ("ADMIN",), ("PASSENGER", "passenger")])
def test_an_access_rule_must_name_known_roles(roles):
    with pytest.raises(ValueError):
        auth.role_required(*roles)


def test_an_account_cannot_be_given_a_role_outside_the_three(conn):
    for role in ("ADMIN", "", "passenger"):
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE app_user SET role = ? WHERE email = ?", (role, DISPATCHER[0]))
    with pytest.raises(sqlite3.IntegrityError):   # a passenger login must belong to a passenger, staff must not
        conn.execute("UPDATE app_user SET role = 'DISPATCHER' WHERE email = ?", (PASSENGER[0],))


def test_a_role_is_read_from_the_database_on_every_request(app, conn):
    """The role is not carried in the cookie, so removing it takes effect on
    the very next request without waiting for the user to sign in again."""
    client = signed_in(app, "DISPATCHER")
    assert client.get("/ops").status_code == 200
    conn.execute("UPDATE app_user SET role = 'CREW_SCHEDULER' WHERE email = ?", (DISPATCHER[0],))
    assert client.get("/ops").status_code == 403
    assert client.get("/crew").status_code == 200


# ========================================================= 2. passwords

def test_every_account_has_its_own_salt_and_hash(conn):
    """Regression: the five passenger demo accounts shared one stored hash,
    so cracking one would have cracked all five."""
    hashes = [row[0] for row in conn.execute("SELECT password_hash FROM app_user ORDER BY email")]
    assert len(hashes) == len(seed.DEMO_STAFF) + len(seed.DEMO_PASSENGERS) == 7
    assert len(set(hashes)) == 7
    parts = [value.split("$") for value in hashes]
    assert all(len(part) == 3 and part[0] == seed.PASSWORD_METHOD for part in parts)
    salts = [part[1] for part in parts]
    assert len(set(salts)) == 7 and all(len(salt) >= 16 for salt in salts)


def test_no_password_is_stored_anywhere_in_the_database(app, conn):
    client = app.test_client()
    sign_in(client, PASSENGER[0], "a-wrong-guess-412")
    sign_in(client, *PASSENGER)
    secrets = [seed.DEMO_PASSENGER_PASSWORD, "a-wrong-guess-412"] + [staff[2] for staff in seed.DEMO_STAFF]
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
        for row in conn.execute(f"SELECT * FROM {table}"):
            text = " ".join(str(value) for value in row)
            assert not any(secret in text for secret in secrets), table


def _page_without_what_legitimately_varies(response):
    page = response.get_data(as_text=True)
    page = re.sub(r'name="csrf_token" value="[^"]+"', "", page)
    return re.sub(r'name="email"[^>]*>', "", page)


def test_every_refused_sign_in_gets_the_same_status_and_the_same_page(app, client, conn):
    for _ in range(app.config["MAX_FAILED_LOGINS"]):
        sign_in(client, OTHER_PASSENGER[0], "wrong")
    refusals = {
        "wrong password": sign_in(client, PASSENGER[0], "wrong"),
        "no such account": sign_in(client, "nobody.here@example.com", "wrong"),
        "locked, wrong password": sign_in(client, OTHER_PASSENGER[0], "wrong"),
        "locked, right password": sign_in(client, *OTHER_PASSENGER),
    }
    assert {response.status_code for response in refusals.values()} == {401}
    pages = {name: _page_without_what_legitimately_varies(response) for name, response in refusals.items()}
    assert len(set(pages.values())) == 1
    assert auth.GENERIC_FAILURE in pages["wrong password"]
    headers = {name: sorted(key for key, _ in response.headers if key != "Set-Cookie")
               for name, response in refusals.items()}
    assert len({tuple(value) for value in headers.values()}) == 1


def test_every_sign_in_attempt_does_one_password_check_of_the_same_cost(app, client, conn, monkeypatch):
    """Equal work: whether the account exists, is locked, or the password is
    right, the server runs exactly one slow hash comparison, at the same
    strength, so the response time says nothing about the account."""
    checked = []
    real = auth.check_password_hash

    def counting(stored_hash, password):
        checked.append(stored_hash)
        return real(stored_hash, password)

    monkeypatch.setattr(auth, "check_password_hash", counting)

    def attempts(email, password):
        checked.clear()
        sign_in(client, email, password)
        return list(checked)

    for _ in range(app.config["MAX_FAILED_LOGINS"]):
        sign_in(client, OTHER_PASSENGER[0], "wrong")
    cases = {
        "wrong password": attempts(PASSENGER[0], "wrong"),
        "no such account": attempts("nobody.here@example.com", "wrong"),
        "locked, wrong password": attempts(OTHER_PASSENGER[0], "wrong"),
        "locked, right password": attempts(*OTHER_PASSENGER),
        "right password": attempts(*PASSENGER),
    }
    assert {name: len(hashes) for name, hashes in cases.items()} == {name: 1 for name in cases}
    methods = {hashes[0].split("$")[0] for hashes in cases.values()}
    assert methods == {seed.PASSWORD_METHOD}
    stored = {row[0] for row in conn.execute("SELECT password_hash FROM app_user")}
    assert cases["no such account"][0] not in stored   # a decoy, never a real account's hash


# =========================================================== 3. lockout

def test_the_shipped_policy_is_five_failures_and_five_minutes(tmp_path, seeded_template):
    import shutil

    path = tmp_path / "defaults.sqlite3"
    shutil.copy(seeded_template, path)
    app = create_app({"DATABASE": str(path), "SECRET_KEY": "test-only-key"})   # no overrides
    assert (app.config["MAX_FAILED_LOGINS"], app.config["LOCKOUT_MINUTES"]) == (5, 5)


def test_the_fifth_failure_locks_the_account_for_five_minutes_and_the_fourth_does_not(client, conn):
    for attempt in range(1, 5):
        assert sign_in(client, PASSENGER[0], f"wrong-{attempt}").status_code == 401
    state = account(conn, PASSENGER[0])
    assert (state["failed_logins"], state["locked_until"]) == (4, None)
    assert audit_rows(conn, "ACCOUNT_LOCKED") == []

    before = db.utc_now()
    assert sign_in(client, PASSENGER[0], "wrong-5").status_code == 401
    after = db.utc_now()
    locked_until = db.from_ts(account(conn, PASSENGER[0])["locked_until"])
    assert before + timedelta(minutes=5) - timedelta(seconds=1) <= locked_until <= after + timedelta(minutes=5)
    locks = audit_rows(conn, "ACCOUNT_LOCKED")
    assert len(locks) == 1 and locks[0]["actor_label"] == PASSENGER[0]


def test_attempts_during_a_lock_neither_extend_it_nor_get_in(client, conn):
    for _ in range(5):
        sign_in(client, PASSENGER[0], "wrong")
    locked_until = account(conn, PASSENGER[0])["locked_until"]
    for password in ("wrong", "wrong", PASSENGER[1], "wrong", "wrong", "wrong"):
        assert sign_in(client, PASSENGER[0], password).status_code == 401
    state = account(conn, PASSENGER[0])
    assert state["locked_until"] == locked_until and state["failed_logins"] == 0
    assert len(audit_rows(conn, "ACCOUNT_LOCKED")) == 1
    assert client.get("/trips").status_code == 302


@pytest.mark.parametrize("seconds_left, status", [(2, 401), (-1, 302)])
def test_the_lock_ends_by_itself_when_the_five_minutes_are_up(client, conn, seconds_left, status):
    for _ in range(5):
        sign_in(client, PASSENGER[0], "wrong")
    conn.execute("UPDATE app_user SET locked_until = ? WHERE email = ?",
                 (db.to_ts(db.utc_now() + timedelta(seconds=seconds_left)), PASSENGER[0]))
    assert sign_in(client, *PASSENGER).status_code == status


def test_the_count_is_of_consecutive_failures(client, conn):
    for _ in range(4):
        sign_in(client, PASSENGER[0], "wrong")
    assert sign_in(client, *PASSENGER).status_code == 302
    sign_out(client)
    for _ in range(4):
        assert sign_in(client, PASSENGER[0], "wrong").status_code == 401
    assert account(conn, PASSENGER[0])["locked_until"] is None


# ========================================================== 4. sessions

def test_signing_in_always_issues_a_new_session_key(client, conn):
    """Session fixation: a key planted in the browser before sign-in must not
    become the signed-in session."""
    client.get("/login")
    with client.session_transaction() as session:
        session["sid"] = "key-chosen-by-an-attacker"
    sign_in(client, *PASSENGER)
    with client.session_transaction() as session:
        first = session["sid"]
    assert first != "key-chosen-by-an-attacker" and len(first) >= 43
    stored = {row[0] for row in conn.execute("SELECT session_key_hash FROM user_session")}
    assert auth._hash_session_key("key-chosen-by-an-attacker") not in stored

    sign_out(client)
    sign_in(client, *PASSENGER)
    with client.session_transaction() as session:
        assert session["sid"] != first
    assert conn.execute("SELECT COUNT(*) FROM user_session").fetchone()[0] == 2


def test_the_cookie_carries_a_key_and_nothing_about_the_account(client):
    sign_in(client, *PASSENGER)
    with client.session_transaction() as session:
        assert set(session) <= {"sid", "csrf", "_permanent", "_flashes"}
        carried = json.dumps(dict(session))
    assert PASSENGER[0] not in carried and "PASSENGER" not in carried


def test_the_shipped_idle_limit_is_thirty_minutes(tmp_path, seeded_template):
    import shutil

    path = tmp_path / "defaults.sqlite3"
    shutil.copy(seeded_template, path)
    app = create_app({"DATABASE": str(path), "SECRET_KEY": "test-only-key"})
    assert app.config["SESSION_IDLE_MINUTES"] == 30
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True and app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


@pytest.mark.parametrize("idle_minutes, status", [(29, 200), (31, 302)])
def test_a_session_ends_after_thirty_idle_minutes_not_before(client, conn, idle_minutes, status):
    sign_in(client, *PASSENGER)
    make_sessions_idle(conn, idle_minutes)
    assert client.get("/trips").status_code == status


def test_an_idle_timeout_is_audited(app, client, conn):
    sign_in(client, *PASSENGER)
    make_sessions_idle(conn, app.config["SESSION_IDLE_MINUTES"] + 1)
    client.get("/trips")
    client.get("/trips")
    expired = audit_rows(conn, "SESSION_EXPIRED")
    assert len(expired) == 1 and expired[0]["actor_label"] == PASSENGER[0]
    assert json.loads(expired[0]["detail"]) == {"reason": "idle_timeout"}


def test_signing_out_ends_that_session_only(app, conn):
    laptop, phone = signed_in(app, "PASSENGER"), signed_in(app, "PASSENGER")
    sign_out(laptop)
    assert laptop.get("/trips").status_code == 302
    assert phone.get("/trips").status_code == 200
    assert conn.execute("SELECT COUNT(*) FROM user_session WHERE ended_at IS NULL").fetchone()[0] == 1


def test_over_https_the_cookie_is_marked_secure_and_the_browser_is_told_to_stay_on_https(tmp_path, seeded_template, client):
    import shutil

    path = tmp_path / "https.sqlite3"
    shutil.copy(seeded_template, path)
    https = create_app({"TESTING": True, "DATABASE": str(path), "SECRET_KEY": "test-only-key",
                        "SESSION_COOKIE_SECURE": True}).test_client()
    response = sign_in(https, *PASSENGER)
    cookie = next(h for h in response.headers.getlist("Set-Cookie") if h.startswith("skyconnect_session="))
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert response.headers["Strict-Transport-Security"].startswith("max-age=31536000")
    assert "Strict-Transport-Security" not in client.get("/").headers   # plain http demo: header would be ignored


# ================================================== 5. forged requests

def post_rules(app):
    return sorted((rule for rule in app.url_map.iter_rules() if "POST" in rule.methods), key=lambda rule: rule.rule)


def _bad_tokens(client, other_sessions_token, form_page="/"):
    good = csrf(client, form_page)
    return {
        "no token": {},
        "empty": {"csrf_token": ""},
        "a guess": {"csrf_token": "guess"},
        "another session's token": {"csrf_token": other_sessions_token},
        "right token with one character changed": {"csrf_token": good[:-1] + ("A" if good[-1] != "A" else "B")},
        "right token with a suffix": {"csrf_token": good + "x"},
        "not ASCII": {"csrf_token": "é" * 43},
        "a NUL byte": {"csrf_token": "\x00" * 43},
        "very long": {"csrf_token": "x" * 5000},
        "sent as a file": {"csrf_token": (io.BytesIO(good.encode()), "token.txt")},
        "wrong one first, right one second": [("csrf_token", "guess"), ("csrf_token", good)],
    }


def test_every_state_changing_route_refuses_every_kind_of_bad_token(app, conn):
    """Each POST route x each malformed, missing or foreign token: a clean
    400, never a server error, nothing changed, and one audit record."""
    rules = post_rules(app)
    assert {rule.endpoint for rule in rules} >= {"auth.login", "auth.logout", "dispatch.disrupt",
                                                  "passenger.rebook", "crew.replace_crew"}
    stranger = app.test_client()
    foreign = csrf(stranger)
    refusals = 0
    for rule in rules:
        role = (getattr(app.view_functions[rule.endpoint], "required_roles", None) or ["PASSENGER"])[0]
        client = app.test_client() if rule.endpoint == "auth.login" else signed_in(app, role)
        path = path_for(rule, conn)
        fields = {"email": PASSENGER[0], "password": PASSENGER[1], "status": "DELAYED", "minutes": "45",
                  "reason": "Weather", "flight_id": seed.stable_id("flight", "SC103")}
        before = business_state(conn)
        form_page = "/login" if rule.endpoint == "auth.login" else "/"
        for name, token in _bad_tokens(client, foreign, form_page).items():
            data = MultiDict(list(fields.items()) + token) if isinstance(token, list) else dict(fields, **token)
            response = client.post(path, data=data)
            page = response.get_data(as_text=True)
            assert response.status_code == 400, (rule.rule, name)
            assert "could not be processed" in page and not any(word in page for word in INTERNALS), (rule.rule, name)
            refusals += 1
        assert business_state(conn) == before, rule.rule
    rejected = audit_rows(conn, "CSRF_REJECTED")
    assert len(rejected) == refusals == len(rules) * 11
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE action = 'LOGIN_SUCCESS'").fetchone()[0] == len(rules) - 1


def test_a_forged_request_is_audited_against_its_user_without_the_token(app, conn):
    client = signed_in(app, "DISPATCHER")
    token = csrf(client, "/")
    path = f"/ops/{seed.stable_id('flight', 'SC101')}/disruption"
    client.post(path, data={"status": "CANCELLED", "reason": "Forged", "csrf_token": "forged-token-value"})
    app.test_client().post(path, data={"status": "CANCELLED", "reason": "Forged"})
    rows = conn.execute("SELECT actor_label, outcome, detail FROM audit_log WHERE action = 'CSRF_REJECTED'"
                        " ORDER BY audit_id").fetchall()
    assert [(row["actor_label"], row["outcome"]) for row in rows] == [(DISPATCHER[0], "DENIED"), ("anonymous", "DENIED")]
    assert json.loads(rows[0]["detail"]) == {"method": "POST", "path": path, "reason": "token_mismatch"}
    assert json.loads(rows[1]["detail"])["reason"] == "token_missing"
    everything = " ".join(str(value) for row in conn.execute("SELECT * FROM audit_log") for value in row)
    assert "forged-token-value" not in everything and token not in everything
    assert conn.execute("SELECT flight_status FROM flight WHERE flight_number = 'SC101'").fetchone()[0] == "ON_TIME"


def test_state_changes_only_ever_happen_by_post(app):
    for rule in app.url_map.iter_rules():
        assert rule.methods <= {"GET", "HEAD", "OPTIONS", "POST"}, rule.rule
        if "POST" in rule.methods and rule.endpoint != "auth.login":
            assert "GET" not in rule.methods, rule.rule   # an action can never be triggered by a link or an image


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
def test_other_state_changing_methods_are_refused_cleanly(app, conn, method):
    client = signed_in(app, "DISPATCHER")
    before = business_state(conn)
    for path in ("/ops", f"/ops/{seed.stable_id('flight', 'SC101')}/disruption", "/logout", "/"):
        with_token = client.open(path, method=method, data={"csrf_token": csrf(client, "/")})
        without = client.open(path, method=method)
        assert (with_token.status_code, without.status_code) == (405, 400)
    assert business_state(conn) == before


# ================================================= 6. booking ownership

def test_someone_elses_booking_and_a_booking_that_does_not_exist_are_the_same_response(app, conn):
    """Indistinguishable down to the byte, for the page and for the rebooking
    action, so a passenger cannot learn which booking ids are real."""
    client = signed_in(app, "PASSENGER")
    theirs = booking_of(conn, OTHER_PASSENGER[0])["booking_id"]
    missing = str(uuid.uuid4())
    token = csrf(client, "/")
    target = seed.stable_id("flight", "SC103")

    def essentials(response):
        return (response.status_code, response.get_data(),
                sorted((key, value) for key, value in response.headers if key not in ("Set-Cookie", "Date")))

    assert essentials(client.get(f"/trips/{theirs}")) == essentials(client.get(f"/trips/{missing}"))
    refused = client.post(f"/trips/{theirs}/rebook", data={"csrf_token": token, "flight_id": target})
    absent = client.post(f"/trips/{missing}/rebook", data={"csrf_token": token, "flight_id": target})
    assert essentials(refused) == essentials(absent)
    assert refused.status_code == 404 and theirs.encode() not in refused.get_data()


def test_a_refused_rebooking_of_someone_elses_trip_changes_nothing_and_is_audited(app, conn):
    dispatcher = signed_in(app, "DISPATCHER")
    dispatcher.post(f"/ops/{seed.stable_id('flight', 'SC101')}/disruption",
                    data={"csrf_token": csrf(dispatcher, "/"), "status": "DELAYED", "minutes": "90", "reason": "Weather"})
    client = signed_in(app, "PASSENGER")                       # Avery Collins
    theirs = booking_of(conn, "lucia.ferrer@example.com")      # disrupted and rebookable, but not Avery's
    assert theirs["booking_status"] == "DISRUPTED"
    before = business_state(conn)
    response = client.post(f"/trips/{theirs['booking_id']}/rebook",
                           data={"csrf_token": csrf(client, "/"), "flight_id": seed.stable_id("flight", "SC103")})
    assert response.status_code == 404
    assert business_state(conn) == before
    denied = conn.execute("SELECT actor_label, entity_id, detail FROM audit_log WHERE action = 'ACCESS_DENIED'").fetchall()
    assert [(row["actor_label"], row["entity_id"]) for row in denied] == [(PASSENGER[0], theirs["booking_id"])]


def test_staff_roles_cannot_open_a_passengers_booking_either(app, conn):
    mine = booking_of(conn, PASSENGER[0])["booking_id"]
    for role in ("DISPATCHER", "CREW_SCHEDULER"):
        client = signed_in(app, role)
        assert client.get(f"/trips/{mine}").status_code == 403
        assert client.post(f"/trips/{mine}/rebook", data={"csrf_token": csrf(client, "/")}).status_code == 403


def test_the_trip_list_never_contains_another_passengers_reference_for_any_demo_passenger(app, conn):
    for _, email, _, _ in seed.DEMO_PASSENGERS:
        client = app.test_client()
        sign_in(client, email, seed.DEMO_PASSENGER_PASSWORD)
        page = client.get("/trips").get_data(as_text=True)
        own = {row[0] for row in conn.execute(
            "SELECT b.external_booking_ref FROM booking_reference b JOIN passenger p USING (passenger_id)"
            " WHERE p.email = ?", (email,))}
        shown = set(re.findall(r"\b[A-Z0-9]{6}\b", page)) & {
            row[0] for row in conn.execute("SELECT external_booking_ref FROM booking_reference")}
        assert shown == own and len(own) == 1


# ============================================================= 7. audit

def test_every_security_event_is_audited_and_no_record_holds_a_secret(app, conn):
    """One of each: sign-in, failed sign-in, lockout, refusal by role, refusal
    by ownership, forged request, idle timeout, sign-out. Then read the whole
    audit trail for anything that would let a reader sign in."""
    client = app.test_client()
    typed = ["Wrong-Guess-1", "Wrong-Guess-2", "Wrong-Guess-3", "Wrong-Guess-4", "Wrong-Guess-5"]
    for password in typed:
        sign_in(client, OTHER_PASSENGER[0], password)                      # failures, then a lock
    sign_in(client, "nobody.here@example.com", "Unknown-Account-Guess")

    sign_in(client, *PASSENGER)
    with client.session_transaction() as session:
        secrets = [session["sid"], auth._hash_session_key(session["sid"]), session["csrf"]]
    client.get("/ops")                                                      # wrong role
    client.get("/trips/" + booking_of(conn, OTHER_PASSENGER[0])["booking_id"])   # not the owner
    client.post("/logout", data={"csrf_token": "Forged-Token"})             # forged
    sign_out(client)

    sign_in(client, *DISPATCHER)
    with client.session_transaction() as session:
        secrets += [session["sid"], auth._hash_session_key(session["sid"]), session["csrf"]]
    make_sessions_idle(conn, app.config["SESSION_IDLE_MINUTES"] + 1)
    client.get("/ops")                                                      # idle timeout

    recorded = {row[0] for row in conn.execute("SELECT DISTINCT action FROM audit_log")}
    assert recorded >= {"LOGIN_SUCCESS", "LOGIN_FAILED", "ACCOUNT_LOCKED", "ACCESS_DENIED",
                        "CSRF_REJECTED", "SESSION_EXPIRED", "LOGOUT"}
    reasons = {json.loads(row[0]).get("reason") for row in conn.execute("SELECT detail FROM audit_log")}
    assert reasons >= {"wrong_password", "unknown_account", "not_the_owner", "token_mismatch", "idle_timeout"}

    secrets += typed + ["Unknown-Account-Guess", "Forged-Token", PASSENGER[1], DISPATCHER[1]]
    trail = "\n".join(" ".join(str(value) for value in row) for row in conn.execute("SELECT * FROM audit_log"))
    assert [secret for secret in secrets if secret in trail] == []
    assert "nobody.here@example.com" not in trail   # an unknown address may be someone's mistyped password
    assert "password" not in trail.lower().replace("wrong_password", "")


def test_each_audit_record_says_who_what_and_when(app, conn):
    client = signed_in(app, "CREW_SCHEDULER")
    client.get("/ops")
    row = conn.execute("SELECT * FROM audit_log WHERE action = 'ACCESS_DENIED'").fetchone()
    assert row["actor_user_id"] == seed.stable_id("user", "scheduler") and row["actor_label"] == SCHEDULER[0]
    assert row["outcome"] == "DENIED" and row["entity_type"] == "route"
    assert json.loads(row["detail"]) == {"allowed": ["DISPATCHER"], "path": "/ops", "role": "CREW_SCHEDULER"}
    assert db.utc_now() - db.from_ts(row["created_at"]) < timedelta(minutes=1)


def test_a_signed_out_visitor_is_sent_to_sign_in_without_an_audit_record(client, conn):
    """A deliberate boundary: being asked to sign in is not a refusal. Only
    what the visitor does next (a sign-in attempt) is recorded, so a crawler
    cannot fill the audit trail by requesting protected addresses."""
    before = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    for path in ("/trips", "/ops", "/crew"):
        assert client.get(path).status_code == 302
    assert conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == before


# ==================================================== 8. web protections

def _one_of_each_response(app, conn):
    visitor, passenger = app.test_client(), signed_in(app, "PASSENGER")
    mine = booking_of(conn, PASSENGER[0])["booking_id"]
    token = csrf(passenger, "/")
    return {
        "200 public page": visitor.get("/"),
        "200 health (JSON)": visitor.get("/health"),
        "200 stylesheet": visitor.get("/static/style.css"),
        "200 sign-in form": visitor.get("/login"),
        "302 to sign-in": visitor.get("/trips"),
        "400 validation": visitor.post("/login", data={"csrf_token": csrf(visitor), "email": "x", "password": "y"}),
        "401 refused sign-in": sign_in(visitor, PASSENGER[0], "wrong"),
        "404 signed out": visitor.get("/no-such-page"),
        "405 signed out": visitor.get("/logout"),
        "200 signed in": passenger.get("/trips"),
        "200 own booking": passenger.get(f"/trips/{mine}"),
        "303 after an action": passenger.post(f"/trips/{mine}/rebook", data={"csrf_token": token, "flight_id": "x"}),
        "400 forged": passenger.post(f"/trips/{mine}/rebook", data={"flight_id": "x"}),
        "403 wrong role": passenger.get("/ops"),
        "404 signed in": passenger.get(f"/trips/{uuid.uuid4()}"),
        "405 signed in": passenger.get("/logout"),
        "413 too large": passenger.post("/logout", data={"csrf_token": token, "padding": "x" * 100_000}),
        "302 signed in visiting sign-in": passenger.get("/login"),
        "302 sign-out": sign_out(passenger),
    }


def test_every_kind_of_response_carries_the_security_headers(app, conn):
    responses = _one_of_each_response(app, conn)
    assert {name.split()[0] for name in responses} == {"200", "302", "303", "400", "401", "403", "404", "405", "413"}
    for name, response in responses.items():
        assert str(response.status_code) == name.split()[0], name
        missing = [header for header in SECURITY_HEADERS if header not in response.headers]
        assert missing == [], name
        assert response.headers["X-Content-Type-Options"] == "nosniff" and response.headers["X-Frame-Options"] == "DENY"
        policy = response.headers["Content-Security-Policy"]
        assert "default-src 'self'" in policy and "frame-ancestors 'none'" in policy and "form-action 'self'" in policy
        assert "unsafe" not in policy and "*" not in policy, name
        assert "Server" not in response.headers and "X-Powered-By" not in response.headers


def test_a_server_error_page_carries_the_headers_too(app):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/__fails")
    @auth.role_required("PASSENGER")
    def fails():
        raise sqlite3.OperationalError("no such table: secret_table")

    response = signed_in(app, "PASSENGER").get("/__fails")
    page = response.get_data(as_text=True)
    assert response.status_code == 500 and "Something went wrong" in page
    assert [header for header in SECURITY_HEADERS if header not in response.headers] == []
    assert response.headers["Cache-Control"] == "no-store"
    assert "secret_table" not in page and not any(word in page for word in INTERNALS)


def test_nothing_shown_to_a_signed_in_user_may_be_cached(app, conn):
    """Otherwise the Back button, or a shared computer's cache, shows the
    last person's trips after they have signed out."""
    checked = 0
    for rule in protected_rules(app):
        for role in app.view_functions[rule.endpoint].required_roles:
            if rule.endpoint == "auth.logout":
                continue
            client = signed_in(app, role)
            response = call(client, rule, path_for(rule, conn), token=csrf(client, "/"))
            assert response.headers.get("Cache-Control") == "no-store", (rule.rule, role, response.status_code)
            checked += 1
    assert checked >= 8
    for name, response in _one_of_each_response(app, conn).items():
        signed_in_or_sign_in_form = "signed in" in name or "sign-in" in name or "sign-out" in name or name[:3] in ("303", "403", "413") \
            or "own booking" in name or "forged" in name
        if signed_in_or_sign_in_form and "302 to sign-in" != name:
            assert response.headers.get("Cache-Control") == "no-store", name


def test_no_error_page_reveals_what_the_server_is_built_from(app, conn):
    for name, response in _one_of_each_response(app, conn).items():
        if response.status_code >= 400:
            page = response.get_data(as_text=True)
            assert [word for word in INTERNALS if word in page] == [], name
            assert "<h1>" in page and "SkyConnect" in page, name     # the app's own page, not the framework's


def test_the_running_server_does_not_announce_its_software(app):
    """Regression: the built-in server sent 'Server: Werkzeug/3.x Python/3.x'
    with every response. Checked against a real listening server, because the
    test client never produces that header."""
    server = make_server("127.0.0.1", 0, app, request_handler=security.QuietRequestHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        connection.request("GET", "/no-such-page")
        response = connection.getresponse()
        headers = {key.lower(): value for key, value in response.getheaders()}
        response.read()
        connection.close()
    finally:
        server.shutdown()
        thread.join(timeout=10)
        server.server_close()
    assert response.status == 404
    assert headers["server"] == "SkyConnect"
    assert not any(word in " ".join(headers.values()).lower() for word in ("werkzeug", "python", "flask"))
    assert headers["x-content-type-options"] == "nosniff"


def test_the_start_command_uses_that_quiet_server(app):
    tree = ast.parse((ROOT / "run.py").read_text(encoding="utf-8"))
    run = next(node for node in ast.walk(tree)
               if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "run")
    handler = {keyword.arg: keyword.value for keyword in run.keywords}["request_handler"]
    assert isinstance(handler, ast.Name) and handler.id == "QuietRequestHandler"


OFF_SITE = [
    "https://evil.example/steal", "http://evil.example", "//evil.example", "///evil.example", "/\\evil.example",
    "\\\\evil.example", "/\t/evil.example", "/\n/evil.example", " //evil.example", "https:evil.example",
    "javascript:alert(1)", "data:text/html,x", "evil.example", "trips", "@evil.example", "/" + "a" * 400,
]


@pytest.mark.parametrize("target", OFF_SITE)
def test_the_return_address_after_sign_in_is_only_ever_a_path_on_this_site(client, target):
    response = sign_in(client, *PASSENGER, next=target)
    assert response.status_code == 302 and response.headers["Location"] == "/trips"
    page = client.get("/login", query_string={"next": target})   # already signed in: straight to the workspace
    assert page.headers["Location"] == "/trips"


def test_an_off_site_return_address_is_not_even_carried_in_the_form(client):
    page = client.get("/login", query_string={"next": "https://evil.example/steal"}).get_data(as_text=True)
    assert "evil.example" not in page
    kept = client.get("/login", query_string={"next": "/trips"}).get_data(as_text=True)
    assert 'name="next" value="/trips"' in kept


def test_every_redirect_the_app_sends_stays_on_this_site(app, conn):
    locations = [response.headers["Location"] for response in _one_of_each_response(app, conn).values()
                 if "Location" in response.headers]
    for role in auth.ROLES:
        client = app.test_client()
        locations.append(sign_in(client, *ACCOUNTS[role]).headers["Location"])
        for rule in post_rules(app):
            if rule.endpoint not in ("auth.login", "auth.logout") and role in app.view_functions[rule.endpoint].required_roles:
                response = call(client, rule, path_for(rule, conn), token=csrf(client, "/"), status="DELAYED",
                                minutes="45", reason="Weather", flight_id=seed.stable_id("flight", "SC103"))
                if "Location" in response.headers:
                    locations.append(response.headers["Location"])
    assert len(locations) >= 10
    assert [location for location in locations if not re.match(r"^/(?![/\\])", location)] == []
