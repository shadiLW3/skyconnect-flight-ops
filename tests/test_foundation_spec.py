"""Stage 1 review: at least one test for every line of the foundation specification.

Sections follow the specification: stack, database model, integrity rules,
transactions, seed data, public pages. Tests that already existed for a line
stay in test_foundation.py; this file holds the ones the review added.
"""
import ast
import importlib.util
import itertools
import sqlite3
import sysconfig
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from flask import has_request_context

from app import create_app, db, seed
from test_auth import DISPATCHER, PASSENGER, SCHEDULER, csrf, sign_in, sign_out
from test_crew_replacement import confirm as confirm_replacement, review
from test_crew_rest import alerts, assignments, submit_disruption
from test_rebooking import confirm as confirm_rebooking, flight, passenger, trip

ROOT = Path(__file__).resolve().parents[1]
APP_SOURCES = sorted((ROOT / "app").glob("*.py")) + [ROOT / "run.py", ROOT / "manage.py"]


def scalar(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


# =========================================================== 1. the stack

@pytest.mark.parametrize("path", APP_SOURCES, ids=lambda p: p.name)
def test_source_runs_on_python_3_9(path):
    """No syntax newer than 3.9, and no `X | Y` type hints that 3.9 would
    evaluate at import time."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path), feature_version=(3, 9))
    deferred = any(
        isinstance(node, ast.ImportFrom) and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in tree.body
    )
    if deferred:
        return
    hints = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            hints += [arg.annotation for arg in node.args.args + node.args.kwonlyargs] + [node.returns]
        elif isinstance(node, ast.AnnAssign):
            hints.append(node.annotation)
    unions = [
        hint for hint in hints if hint is not None
        and any(isinstance(part, ast.BinOp) and isinstance(part.op, ast.BitOr) for part in ast.walk(hint))
    ]
    assert unions == []


def test_the_app_needs_nothing_beyond_flask_and_the_standard_library():
    """'No other services': there is no database driver, cache client, queue
    client or HTTP client to connect to anything."""
    stdlib = Path(sysconfig.get_paths()["stdlib"]).resolve()
    allowed = {"flask", "werkzeug", "app", "__future__"}
    outside = set()
    for path in APP_SOURCES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module.split(".")[0]]
            else:
                continue
            for name in names:
                if name in allowed:
                    continue
                origin = getattr(importlib.util.find_spec(name), "origin", None) or ""
                builtin = origin in ("built-in", "frozen")
                in_stdlib = (stdlib in Path(origin).resolve().parents
                             and "site-packages" not in origin and "dist-packages" not in origin) if origin and not builtin else False
                if not (builtin or in_stdlib):
                    outside.add(f"{path.name}: {name}")
    assert outside == set()

    required = {
        line.split(">")[0].split("<")[0].split("=")[0].strip().lower()
        for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines() if line.strip()
    }
    assert required == {"flask", "pytest"}


def test_first_run_builds_and_seeds_the_database_with_no_setup_step(tmp_path):
    """'Starts with one command': nothing has to be created by hand first."""
    path = tmp_path / "not-yet-created" / "fresh.sqlite3"
    app = create_app({"TESTING": True, "DATABASE": str(path), "SECRET_KEY": "test-only-key"})
    assert path.exists()
    conn = db.connect(str(path))
    try:
        assert scalar(conn, "SELECT COUNT(*) FROM flight") == len(seed.FLIGHTS)
        assert scalar(conn, "PRAGMA user_version") == db.SCHEMA_VERSION
    finally:
        conn.close()
    assert app.test_client().get("/").status_code == 200


def test_the_start_command_serves_this_machine_only_with_the_debugger_off():
    tree = ast.parse((ROOT / "run.py").read_text(encoding="utf-8"))
    runs = [node for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "run"]
    assert len(runs) == 1
    options = {keyword.arg: keyword.value for keyword in runs[0].keywords}
    assert ast.literal_eval(options["host"]) == "127.0.0.1"
    assert ast.literal_eval(options["debug"]) is False


# ================================================== 2. the database model

# Assignment 3, Figure 3 and the sample table in section 4.3.1: each
# attribute of the logical model and the column that carries it here.
# "name", "actor_id" and the two "timestamp" attributes were given more
# specific column names. Booking_Reference's "external flight_id" is the one
# attribute not carried: the stand-in reservation system shares our flight
# ids, so it would only repeat booking_reference.flight_id.
LOGICAL_MODEL = {
    "passenger": {"passenger_id": "passenger_id", "name": "full_name", "email": "email",
                  "phone": "phone", "language_preference": "language_preference"},
    "flight": {"flight_id": "flight_id", "flight_number": "flight_number",
               "flight_status": "flight_status", "scheduled_departure": "scheduled_departure"},
    "booking_reference": {"booking_id": "booking_id", "passenger_id": "passenger_id",
                          "flight_id": "flight_id", "external_booking_ref": "external_booking_ref"},
    "rebooking": {"rebooking_id": "rebooking_id", "booking_id": "booking_id",
                  "external_confirmation": "external_confirmation",
                  "transaction_status": "transaction_status"},
    "crew_member": {"crew_id": "crew_id", "qualification": "qualification", "availability": "availability"},
    "crew_assignment": {name: name for name in (
        "assignment_id", "flight_id", "crew_id", "duty_start", "duty_end", "assigned_role",
        "compliance_status", "ruleset_version", "assignment_status", "assigned_by", "assigned_at", "version")},
    "operational_event": {"event_id": "event_id", "aggregate_id": "aggregate_id",
                          "event_type": "event_type", "timestamp": "occurred_at"},
    "audit_log": {"audit_id": "audit_id", "actor_id": "actor_user_id", "action": "action",
                  "timestamp": "created_at"},
}
PROTOTYPE_TABLES = {"app_user", "user_session", "ext_seat_inventory", "notification", "ops_alert"}
# The solid lines of Figure 3: child table, foreign-key column, parent table.
RELATIONSHIPS = [
    ("booking_reference", "passenger_id", "passenger"),
    ("booking_reference", "flight_id", "flight"),
    ("rebooking", "booking_id", "booking_reference"),
    ("crew_assignment", "flight_id", "flight"),
    ("crew_assignment", "crew_id", "crew_member"),
]


@pytest.mark.parametrize("table", sorted(LOGICAL_MODEL))
def test_every_attribute_of_the_assignment_3_logical_model_has_a_column(conn, table):
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    missing = {attribute: column for attribute, column in LOGICAL_MODEL[table].items() if column not in columns}
    assert missing == {}
    key = [row["name"] for row in conn.execute(f"PRAGMA table_info({table})") if row["pk"]]
    assert key == [next(iter(LOGICAL_MODEL[table].values()))]


@pytest.mark.parametrize("child, column, parent", RELATIONSHIPS)
def test_every_relationship_of_the_logical_model_is_a_foreign_key(conn, child, column, parent):
    keys = {(row["from"], row["table"]) for row in conn.execute(f"PRAGMA foreign_key_list({child})")}
    assert (column, parent) in keys
    assert scalar(conn, f"SELECT COUNT(*) FROM pragma_table_info('{child}') WHERE name = ? AND \"notnull\" = 1",
                  (column,)) == 1


def test_the_schema_is_the_logical_model_plus_the_named_prototype_tables_and_nothing_else(conn):
    tables = {row["name"] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
    assert tables == set(LOGICAL_MODEL) | PROTOTYPE_TABLES


# ================================================== 3. integrity rules

def test_every_connection_the_app_opens_enforces_foreign_keys(app):
    direct = db.connect(app.config["DATABASE"])
    try:
        assert scalar(direct, "PRAGMA foreign_keys") == 1
    finally:
        direct.close()
    with app.test_request_context("/"):
        assert scalar(db.get_db(), "PRAGMA foreign_keys") == 1


@pytest.mark.parametrize("verb", ["INSERT OR REPLACE", "REPLACE"])
def test_an_audit_record_cannot_be_overwritten_with_replace(app, verb):
    """Regression: REPLACE deletes the old row without firing the DELETE
    trigger, so it used to overwrite audit history. Uses a plain sqlite3
    connection to show the rule lives in the database, not in app settings."""
    raw = sqlite3.connect(app.config["DATABASE"])
    try:
        audit_id, action = raw.execute("SELECT audit_id, action FROM audit_log ORDER BY audit_id LIMIT 1").fetchone()
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            raw.execute(
                f"{verb} INTO audit_log (audit_id, actor_label, action, entity_type, outcome, created_at)"
                " VALUES (?, 'someone', 'TAMPERED', 'database', 'SUCCESS', ?)", (audit_id, db.now_ts()))
        assert raw.execute("SELECT action FROM audit_log WHERE audit_id = ?", (audit_id,)).fetchone()[0] == action
        count = raw.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        raw.execute("INSERT INTO audit_log (actor_label, action, entity_type, outcome, created_at)"
                    " VALUES ('system', 'NEW_RECORD', 'database', 'SUCCESS', ?)", (db.now_ts(),))
        assert raw.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == count + 1
    finally:
        raw.rollback()
        raw.close()


TIMESTAMP_COLUMNS = {
    "passenger": ["created_at"],
    "crew_member": ["created_at"],
    "app_user": ["locked_until", "created_at"],
    "user_session": ["created_at", "last_seen_at", "ended_at"],
    "flight": ["scheduled_departure", "scheduled_arrival", "estimated_departure", "estimated_arrival", "updated_at"],
    "booking_reference": ["created_at", "updated_at"],
    "rebooking": ["requested_at", "resolved_at"],
    "crew_assignment": ["duty_start", "duty_end", "assigned_at"],
    "operational_event": ["occurred_at", "ingested_at", "published_at"],
    "notification": ["disruption_at", "created_at", "read_at"],
    "ops_alert": ["created_at", "resolved_at"],
    "audit_log": ["created_at"],
}
EVERY_TIMESTAMP = [(table, column) for table, columns in TIMESTAMP_COLUMNS.items() for column in columns]
NOT_THE_FORMAT = [
    "2026-12-09 06:48:00Z",        # space instead of T
    "2026-12-09T06:48:00",         # no zone
    "2026-12-09T06:48:00+00:00",   # offset instead of Z
    "2026-12-09T06:48:00.000Z",    # fractional seconds
    "2026-12-09T01:48:00-05:00",   # local time
    "2026-13-09T06:48:00Z",        # month 13
    "2026-02-30T06:48:00Z",        # 30 February
    "2026-12-09T24:00:00Z",        # hour 24 (SQLite's own parser accepts this one)
    "2026-12-09T06:48:60Z",        # second 60
    "-2026-12-09T06:48:00Z",       # signed year (also accepted by SQLite's parser)
    "2026-12-09T06:48:00z",        # lower-case zone
    " 2026-12-09T06:48:00Z",       # leading space
    "2026-12-09T06:48:00Z ",       # trailing space
    "abcd-ef-ghTij:kl:mnZ",        # right shape, not digits
    "1765262880",                  # epoch seconds
    "",
]


def _add_one_row_to_each_empty_table(conn):
    """The seed leaves five tables empty; give each a valid row to work on."""
    now = db.now_ts()
    user_id = seed.stable_id("user", "dispatcher")
    booking = conn.execute("SELECT booking_id, passenger_id, flight_id FROM booking_reference LIMIT 1").fetchone()
    other_flight = scalar(conn, "SELECT flight_id FROM flight WHERE flight_id <> ? LIMIT 1", (booking["flight_id"],))
    assignment_id = scalar(conn, "SELECT assignment_id FROM crew_assignment LIMIT 1")
    event_id = db.new_id()
    conn.execute("INSERT INTO user_session (session_key_hash, user_id, created_at, last_seen_at) VALUES (?, ?, ?, ?)",
                 ("0" * 64, user_id, now, now))
    conn.execute("INSERT INTO rebooking (rebooking_id, booking_id, from_flight_id, to_flight_id, idempotency_key,"
                 " requested_by, requested_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (db.new_id(), booking["booking_id"], booking["flight_id"], other_flight, db.new_id(), user_id, now))
    conn.execute("INSERT INTO operational_event (event_id, event_type, source_service, aggregate_type, aggregate_id,"
                 " aggregate_version, correlation_id, occurred_at, ingested_at) VALUES (?, 'FlightChanged', 'test',"
                 " 'flight', ?, 99, ?, ?, ?)", (event_id, booking["flight_id"], db.new_id(), now, now))
    conn.execute("INSERT INTO notification (notification_id, passenger_id, flight_id, event_id, channel, language,"
                 " message, delivery_status, disruption_at, created_at) VALUES (?, ?, ?, ?, 'PUSH', 'en', 'x',"
                 " 'DELIVERED', ?, ?)", (db.new_id(), booking["passenger_id"], booking["flight_id"], event_id, now, now))
    conn.execute("INSERT INTO ops_alert (alert_id, alert_type, target_role, assignment_id, message, created_at)"
                 " VALUES (?, 'CREW_GAP', 'DISPATCHER', ?, 'x', ?)", (db.new_id(), assignment_id, now))


def test_the_timestamp_list_names_every_timestamp_column_in_the_schema(conn):
    """A new timestamp column cannot be added without also adding its check:
    this fails until the column is listed above, and the next test then
    demands the check."""
    found = set()
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
        for row in conn.execute(f"PRAGMA table_info({table})"):
            name = row["name"]
            if name.endswith(("_at", "_until")) or name.startswith(("scheduled_", "estimated_", "duty_")):
                found.add((table, name))
    assert found == set(EVERY_TIMESTAMP)
    assert len(EVERY_TIMESTAMP) == 28


@pytest.mark.parametrize("table, column", EVERY_TIMESTAMP, ids=lambda value: value)
def test_every_timestamp_column_refuses_anything_but_the_one_utc_format(conn, table, column):
    _add_one_row_to_each_empty_table(conn)
    constraint = f"{table}_{column}_utc"
    for value in NOT_THE_FORMAT:
        # The named constraint must be the one that refuses it, so a different
        # rule on the same column cannot make this pass by accident.
        with pytest.raises(sqlite3.IntegrityError, match=constraint):
            if table == "audit_log":  # its rows cannot be updated at all, so insert instead
                conn.execute("INSERT INTO audit_log (actor_label, action, entity_type, outcome, created_at)"
                             " VALUES ('system', 'X', 'database', 'SUCCESS', ?)", (value,))
            else:
                conn.execute(f"UPDATE {table} SET {column} = ?", (value,))


def test_a_valid_utc_timestamp_is_accepted_and_ordering_by_text_is_ordering_by_time(conn):
    earlier, later = "2026-12-09T06:48:00Z", "2026-12-09T16:05:30Z"
    conn.execute("UPDATE passenger SET created_at = ?", (later,))
    conn.execute("UPDATE passenger SET created_at = ? WHERE rowid = (SELECT MIN(rowid) FROM passenger)", (earlier,))
    assert scalar(conn, "SELECT MIN(created_at) FROM passenger") == earlier
    assert db.from_ts(earlier) < db.from_ts(later) and earlier < later
    assert db.to_ts(datetime(2026, 12, 9, 1, 48, tzinfo=timezone(timedelta(hours=-5)))) == earlier


@pytest.mark.parametrize("table", ["flight", "booking_reference", "crew_assignment"])
def test_version_column_for_optimistic_locking_starts_at_one_and_stays_positive(conn, table):
    assert scalar(conn, f"SELECT COUNT(*) FROM {table} WHERE version <> 1") == 0
    column = next(row for row in conn.execute(f"PRAGMA table_info({table})") if row["name"] == "version")
    assert column["notnull"] == 1 and column["dflt_value"] == "1"
    for value in (0, -1):
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(f"UPDATE {table} SET version = ?", (value,))


def test_every_change_to_a_flight_booking_or_assignment_moves_its_version_forward(app, conn):
    before = {
        "flight": flight(conn, "SC101")["version"],
        "booking": trip(conn, "lucia.ferrer")["version"],
        "assignment": assignments(conn, "SC101")[0]["version"],
    }
    dispatcher = app.test_client()
    sign_in(dispatcher, *DISPATCHER)
    assert submit_disruption(dispatcher, conn, minutes=90).status_code == 303
    after = {
        "flight": flight(conn, "SC101")["version"],
        "booking": trip(conn, "lucia.ferrer")["version"],
        "assignment": assignments(conn, "SC101")[0]["version"],
    }
    assert all(after[name] == before[name] + 1 for name in before)


# ======================================================= 4. transactions

def test_transaction_helper_commits_everything_when_the_block_succeeds(app, conn):
    with db.transaction(conn):
        conn.execute("UPDATE flight SET gate = 'Z98' WHERE flight_number = 'SC101'")
        conn.execute("UPDATE flight SET gate = 'Z99' WHERE flight_number = 'SC103'")
    other = db.connect(app.config["DATABASE"])
    try:
        gates = dict(other.execute("SELECT flight_number, gate FROM flight WHERE flight_number IN ('SC101', 'SC103')").fetchall())
    finally:
        other.close()
    assert gates == {"SC101": "Z98", "SC103": "Z99"}


class _RecordingConnection:
    """Stands in for a request's connection and notes, for every statement,
    its first word and whether a transaction was open when it ran."""

    def __init__(self, conn, sink):
        self._conn, self._sink = conn, sink

    def _note(self, sql):
        words = sql.split(None, 1)
        self._sink.append((words[0].upper() if words else "", self._conn.in_transaction))

    def execute(self, sql, *args):
        self._note(sql)
        return self._conn.execute(sql, *args)

    def executemany(self, sql, *args):
        self._note(sql)
        self._note(sql)        # by definition more than one row
        return self._conn.executemany(sql, *args)

    def __getattr__(self, name):
        return getattr(self._conn, name)


@pytest.fixture()
def statements(monkeypatch):
    """Record what the app runs while serving requests, grouped by
    connection (the app opens one connection per request)."""
    log = defaultdict(list)
    real_connect = db.connect
    numbers = itertools.count()

    def connect(path):
        conn = real_connect(path)
        return _RecordingConnection(conn, log[next(numbers)]) if has_request_context() else conn

    monkeypatch.setattr(db, "connect", connect)
    return log


def _writes_outside_a_transaction(noted):
    return [word for word, in_transaction in noted
            if word in ("INSERT", "UPDATE", "DELETE", "REPLACE") and not in_transaction]


def test_no_request_changes_more_than_one_row_outside_a_transaction(app, conn, statements):
    """Drive every workflow that writes, then check the SQL each request ran:
    any request with two or more writes must have made them between BEGIN and
    COMMIT. A single stand-alone write (one audit row, one session touch) is
    atomic on its own."""
    dispatcher, lucia, avery = app.test_client(), app.test_client(), app.test_client()
    scheduler, stranger = app.test_client(), app.test_client()

    sign_in(stranger, PASSENGER[0], "wrong-password")              # failed sign-in
    sign_in(dispatcher, *DISPATCHER)
    sign_in(scheduler, *SCHEDULER)
    assert submit_disruption(dispatcher, conn, minutes=90).status_code == 303   # delay, notices, crew conflict
    assert dispatcher.get("/trips").status_code == 403                          # audited refusal

    lucia = passenger(app, "lucia.ferrer")
    avery = passenger(app, "avery.collins")
    mine, theirs = trip(conn, "lucia.ferrer"), trip(conn, "avery.collins")
    assert lucia.get("/trips/" + theirs["booking_id"]).status_code == 404       # audited refusal
    app.config["RESERVATION_MODE"] = "unavailable"
    assert "Rebooking pending" in confirm_rebooking(lucia, "/trips/" + mine["booking_id"], flight(conn, "SC103")["flight_id"])
    app.config["RESERVATION_MODE"] = "available"
    assert "Rebooking confirmed" in confirm_rebooking(lucia, "/trips/" + mine["booking_id"], flight(conn, "SC103")["flight_id"])
    assert "no longer available" in confirm_rebooking(avery, "/trips/" + theirs["booking_id"], flight(conn, "SC107")["flight_id"])

    alert = next(row for row in alerts(conn) if row["flight_id"] == seed.stable_id("flight", "SC402"))
    path = f"/crew/conflicts/{alert['alert_id']}"
    _, fields = review(scheduler, path)
    assert confirm_replacement(scheduler, path, fields, key="C4").status_code == 303   # refused: not rated
    _, fields = review(scheduler, path)
    assert confirm_replacement(scheduler, path, fields, key="C2").status_code == 303   # accepted
    assert submit_disruption(dispatcher, conn, number="SC210", status="CANCELLED", minutes="").status_code == 303
    for client in (dispatcher, scheduler, lucia):
        sign_out(client)

    assert len(statements) > 20
    offenders = {}
    for number, noted in statements.items():
        loose = _writes_outside_a_transaction(noted)
        if len(loose) > 1:
            offenders[number] = loose
    assert offenders == {}
    # The recorder does see stand-alone writes: an audited refusal is exactly one.
    assert any(len(_writes_outside_a_transaction(noted)) == 1 for noted in statements.values())
    used_a_transaction = sum(1 for noted in statements.values() if any(word == "BEGIN" for word, _ in noted))
    assert used_a_transaction >= 8


# ========================================================== 5. seed data

FIXED_NOW = datetime(2026, 12, 9, 6, 48, 13, tzinfo=timezone.utc)


def _dump(path):
    conn = db.connect(str(path))
    try:
        dump = {}
        for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
            columns = [row["name"] for row in conn.execute(f"PRAGMA table_info({table})")
                       if row["name"] != "password_hash"]   # each hash has a fresh random salt
            dump[table] = conn.execute(f"SELECT {', '.join(columns)} FROM {table} ORDER BY 1, 2").fetchall()
        return {table: [tuple(row) for row in rows] for table, rows in dump.items()}
    finally:
        conn.close()


def test_seeding_twice_at_the_same_moment_gives_identical_data(tmp_path):
    dumps = []
    for name in ("first.sqlite3", "second.sqlite3"):
        path = tmp_path / name
        db.reset_database(str(path), seed=False)
        conn = db.connect(str(path))
        seed.seed(conn, now=FIXED_NOW)
        conn.close()
        dumps.append(_dump(path))
    assert dumps[0] == dumps[1]
    assert sum(len(rows) for rows in dumps[0].values()) == 884   # every seeded row was compared


def test_the_schedule_is_set_relative_to_the_moment_of_seeding(tmp_path):
    starts = []
    for offset in (timedelta(0), timedelta(days=40, hours=5)):
        path = tmp_path / f"at-{offset.days}.sqlite3"
        db.reset_database(str(path), seed=False)
        conn = db.connect(str(path))
        seed.seed(conn, now=FIXED_NOW + offset)
        starts.append(db.from_ts(scalar(conn, "SELECT scheduled_departure FROM flight WHERE flight_number = 'SC101'")))
        assert scalar(conn, "SELECT COUNT(*) FROM flight WHERE scheduled_departure <= ?",
                      (db.to_ts(FIXED_NOW + offset),)) == 0
        conn.close()
    assert starts[1] - starts[0] == timedelta(days=40, hours=5)
    assert timedelta(hours=3) <= starts[0] - FIXED_NOW < timedelta(hours=4)


def test_passengers_on_the_delayed_flight_cover_all_four_supported_languages(conn):
    with_accounts = {row[0] for row in conn.execute(
        """SELECT p.language_preference FROM passenger p JOIN app_user u USING (passenger_id)
           JOIN booking_reference b USING (passenger_id) JOIN flight f USING (flight_id)
           WHERE f.flight_number = 'SC101'""")}
    everyone = {row[0] for row in conn.execute(
        """SELECT DISTINCT p.language_preference FROM passenger p JOIN booking_reference b USING (passenger_id)
           JOIN flight f USING (flight_id) WHERE f.flight_number = 'SC101'""")}
    assert with_accounts == everyone == {"en", "es", "pt", "ht"}


@pytest.mark.parametrize("minutes, conflicts", [(30, 0), (31, 1), (90, 1), (600, 1)])
def test_a_delay_over_thirty_minutes_creates_exactly_one_rest_conflict(app, conn, minutes, conflicts):
    dispatcher = app.test_client()
    sign_in(dispatcher, *DISPATCHER)
    assert submit_disruption(dispatcher, conn, minutes=minutes).status_code == 303
    flagged = conn.execute(
        """SELECT c.full_name, f.flight_number FROM crew_assignment a JOIN crew_member c USING (crew_id)
           JOIN flight f USING (flight_id)
           WHERE a.assignment_status = 'ACTIVE' AND a.compliance_status = 'CONFLICT'""").fetchall()
    assert [tuple(row) for row in flagged] == [("Elena Marlowe", "SC402")] * conflicts
    assert scalar(conn, "SELECT COUNT(*) FROM ops_alert WHERE alert_type = 'CREW_REST_CONFLICT'"
                        " AND alert_status = 'OPEN'") == conflicts


def test_that_conflict_has_exactly_one_legal_replacement(app, conn):
    from app import crew_eligibility, crew_rest

    dispatcher = app.test_client()
    sign_in(dispatcher, *DISPATCHER)
    assert submit_disruption(dispatcher, conn, minutes=31).status_code == 303
    alert = next(row for row in alerts(conn) if row["flight_id"] == seed.stable_id("flight", "SC402"))
    pilots = crew_eligibility.evaluate_candidates(conn, crew_rest.conflict(conn, alert["alert_id"]))
    assert [pilot.full_name for pilot in pilots if pilot.eligible] == ["Tomas Ibarra"]
    assert len(pilots) >= 5   # the others are each refused for a reason


# ======================================================== 6. public pages

def test_the_flight_board_and_health_check_need_no_sign_in(client):
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200


def test_health_check_reports_a_database_it_cannot_use(tmp_path):
    """An empty database file with the right version stamp: the app starts,
    and the health check must say so instead of answering ok or crashing."""
    path = tmp_path / "empty.sqlite3"
    raw = sqlite3.connect(str(path))
    raw.execute(f"PRAGMA user_version = {db.SCHEMA_VERSION}")
    raw.commit()
    raw.close()
    app = create_app({"TESTING": True, "DATABASE": str(path), "SECRET_KEY": "test-only-key"})
    response = app.test_client().get("/health")
    assert response.status_code == 503
    assert response.get_json() == {"status": "degraded", "database": "unavailable"}
