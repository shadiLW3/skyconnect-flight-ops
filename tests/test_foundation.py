"""Stage 1 checks: the schema enforces its rules and the seed data is coherent."""
import sqlite3
from datetime import timedelta

import pytest

from app import db, seed

EXPECTED_TABLES = {
    "passenger", "crew_member", "app_user", "user_session", "flight", "ext_seat_inventory",
    "booking_reference", "rebooking", "crew_assignment", "operational_event",
    "notification", "ops_alert", "audit_log",
}


def scalar(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


# ------------------------------------------------------------------ schema

def test_schema_has_every_table(conn):
    tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert EXPECTED_TABLES <= tables


def test_foreign_keys_are_enforced(conn):
    flight_id = scalar(conn, "SELECT flight_id FROM flight LIMIT 1")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO booking_reference (booking_id, passenger_id, flight_id, external_booking_ref,"
            " created_at, updated_at) VALUES ('b-x', 'no-such-passenger', ?, 'ZZZZZZ', ?, ?)",
            (flight_id, db.now_ts(), db.now_ts()),
        )


def test_inventory_cannot_be_oversold(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE ext_seat_inventory SET seats_sold = seats_total + 1")


def test_rebooking_cannot_be_confirmed_without_reservation_system_confirmation(conn):
    booking = conn.execute("SELECT booking_id, flight_id FROM booking_reference LIMIT 1").fetchone()
    other_flight = scalar(conn, "SELECT flight_id FROM flight WHERE flight_id <> ? LIMIT 1", (booking["flight_id"],))
    user_id = scalar(conn, "SELECT user_id FROM app_user LIMIT 1")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO rebooking (rebooking_id, booking_id, from_flight_id, to_flight_id, idempotency_key,"
            " transaction_status, requested_by, requested_at) VALUES ('r-x', ?, ?, ?, 'key-x', 'CONFIRMED', ?, ?)",
            (booking["booking_id"], booking["flight_id"], other_flight, user_id, db.now_ts()),
        )


def test_delayed_flight_needs_a_reason_and_a_later_estimate(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE flight SET flight_status = 'DELAYED' WHERE flight_number = 'SC101'")


def test_timestamps_must_use_the_one_utc_format(conn):
    # Same instant written with a space instead of "T": still earlier than the
    # arrival time, so the only rule it can break is the format check.
    current = scalar(conn, "SELECT estimated_departure FROM flight WHERE flight_number = 'SC101'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE flight SET estimated_departure = ? WHERE flight_number = 'SC101'",
                     (current.replace("T", " "),))
    conn.execute("UPDATE flight SET estimated_departure = ? WHERE flight_number = 'SC101'", (current,))


def test_passenger_accounts_must_link_to_a_passenger_and_staff_must_not(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE app_user SET passenger_id = NULL WHERE role = 'PASSENGER'")
    passenger_id = scalar(conn, "SELECT passenger_id FROM passenger WHERE passenger_id NOT IN"
                                " (SELECT passenger_id FROM app_user WHERE passenger_id IS NOT NULL) LIMIT 1")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE app_user SET passenger_id = ? WHERE role = 'DISPATCHER'", (passenger_id,))


def test_audit_log_is_append_only(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM audit_log") >= 1
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute("UPDATE audit_log SET action = 'TAMPERED'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute("DELETE FROM audit_log")


def test_transaction_rolls_back_every_change_on_error(conn):
    before = scalar(conn, "SELECT gate FROM flight WHERE flight_number = 'SC101'")
    with pytest.raises(RuntimeError):
        with db.transaction(conn):
            conn.execute("UPDATE flight SET gate = 'Z99' WHERE flight_number = 'SC101'")
            raise RuntimeError("fail after the first write")
    assert scalar(conn, "SELECT gate FROM flight WHERE flight_number = 'SC101'") == before


def test_a_database_from_an_older_schema_is_reported_not_silently_used(tmp_path):
    path = tmp_path / "old.sqlite3"
    db.reset_database(str(path), seed=False)
    connection = db.connect(str(path))
    connection.execute("PRAGMA user_version = 1")
    connection.close()
    with pytest.raises(db.SchemaMismatch, match="reset-db"):
        db.ensure_database(str(path))
    assert path.exists()  # the old file is left alone for the user to deal with


# -------------------------------------------------------------------- seed

def test_seed_loads_the_demo_schedule(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM flight") == len(seed.FLIGHTS)
    assert scalar(conn, "SELECT COUNT(*) FROM flight WHERE flight_status <> 'ON_TIME'") == 0
    assert scalar(conn, "SELECT COUNT(*) FROM flight WHERE scheduled_departure <= ?", (db.now_ts(),)) == 0


def test_inventory_matches_bookings_on_every_flight(conn):
    rows = conn.execute(
        """
        SELECT f.flight_number, i.seats_sold,
               (SELECT COUNT(*) FROM booking_reference b
                 WHERE b.flight_id = f.flight_id AND b.booking_status <> 'CANCELLED') AS booked
        FROM flight f JOIN ext_seat_inventory i ON i.flight_id = f.flight_id
        """
    ).fetchall()
    assert len(rows) == len(seed.FLIGHTS)
    for row in rows:
        assert row["seats_sold"] == row["booked"], row["flight_number"]


def test_rebooking_scenario_seats(conn):
    """SC101's alternatives: one roomy, one with a single seat, one full."""
    left = dict(conn.execute(
        "SELECT f.flight_number, i.seats_total - i.seats_sold FROM flight f"
        " JOIN ext_seat_inventory i ON i.flight_id = f.flight_id"
    ).fetchall())
    assert left["SC103"] > 10
    assert left["SC105"] == 1
    assert left["SC107"] == 0


def test_demo_accounts_cover_three_roles_and_passwords_are_hashed(conn):
    roles = {row["role"] for row in conn.execute("SELECT DISTINCT role FROM app_user")}
    assert roles == {"PASSENGER", "DISPATCHER", "CREW_SCHEDULER"}
    plaintexts = {seed.DEMO_PASSENGER_PASSWORD} | {password for _k, _e, password, _r, _n in seed.DEMO_STAFF}
    for row in conn.execute("SELECT password_hash FROM app_user"):
        assert row["password_hash"].startswith("pbkdf2:sha256:")
        assert row["password_hash"] not in plaintexts


def test_no_seeded_personal_data_looks_real(conn):
    for row in conn.execute("SELECT email, phone FROM passenger"):
        assert row["email"].endswith("@example.com")
        assert row["phone"].startswith("+1305555") and row["phone"][8:10] == "01"
    for row in conn.execute("SELECT email FROM app_user WHERE role <> 'PASSENGER'"):
        assert row["email"].endswith("@skyconnect.test")


def test_seeded_roster_starts_legal_with_ten_hours_rest(conn):
    """Every pilot has at least 10 hours between consecutive duties at seed time."""
    by_crew = {}
    for row in conn.execute(
        "SELECT crew_id, duty_start, duty_end FROM crew_assignment"
        " WHERE assignment_status = 'ACTIVE' ORDER BY crew_id, duty_start"
    ):
        by_crew.setdefault(row["crew_id"], []).append(row)
    back_to_back = 0
    for duties in by_crew.values():
        for earlier, later in zip(duties, duties[1:]):
            back_to_back += 1
            rest = db.from_ts(later["duty_start"]) - db.from_ts(earlier["duty_end"])
            assert rest >= timedelta(hours=10)
    assert back_to_back == 1  # only SC101's captain also flies SC402


def test_every_flight_has_a_captain_and_first_officer(conn):
    rows = conn.execute(
        "SELECT f.flight_number, COUNT(a.assignment_id) AS pilots FROM flight f"
        " LEFT JOIN crew_assignment a ON a.flight_id = f.flight_id AND a.assignment_status = 'ACTIVE'"
        " GROUP BY f.flight_id"
    ).fetchall()
    assert all(row["pilots"] == 2 for row in rows)


def test_reseeding_keeps_the_same_ids(tmp_path):
    first, second = tmp_path / "a.sqlite3", tmp_path / "b.sqlite3"
    ids = []
    for path in (first, second):
        db.reset_database(str(path))
        connection = db.connect(str(path))
        ids.append(scalar(connection, "SELECT flight_id FROM flight WHERE flight_number = 'SC101'"))
        connection.close()
    assert ids[0] == ids[1]


# --------------------------------------------------------------------- web

def test_flight_board_lists_every_seeded_flight(client):
    response = client.get("/")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    for number, *_ in seed.FLIGHTS:
        assert number in page


def test_health_check_reports_database_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "ok"}
