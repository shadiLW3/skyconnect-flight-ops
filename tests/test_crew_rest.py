"""Crew duty and rest checks through the Stage 3 dispatcher workflow."""
import json
from datetime import timedelta

import pytest

from app import crew_rest, db
from test_auth import DISPATCHER, SCHEDULER, csrf, sign_in
from test_rebooking import flight


@pytest.fixture
def dispatcher(client):
    assert sign_in(client, *DISPATCHER).status_code == 302
    return client


def submit_disruption(client, conn, number="SC101", minutes=90, status="DELAYED", reason="Weather"):
    flight_id = flight(conn, number)["flight_id"]
    return client.post(f"/ops/{flight_id}/disruption", data={
        "csrf_token": csrf(client, "/ops"), "status": status, "minutes": str(minutes), "reason": reason,
    })


def assignments(conn, number):
    return conn.execute(
        """SELECT a.*, c.full_name FROM crew_assignment AS a JOIN flight AS f USING (flight_id)
           JOIN crew_member AS c USING (crew_id) WHERE f.flight_number = ? ORDER BY a.assigned_role""",
        (number,),
    ).fetchall()


def alerts(conn):
    return conn.execute(
        "SELECT * FROM ops_alert WHERE alert_type = 'CREW_REST_CONFLICT' ORDER BY rowid"
    ).fetchall()


def events(conn, event_type):
    return conn.execute(
        "SELECT * FROM operational_event WHERE event_type = ? ORDER BY rowid", (event_type,),
    ).fetchall()


def audit_entry(conn, action, assignment_id):
    return conn.execute(
        "SELECT * FROM audit_log WHERE action = ? AND entity_id = ? ORDER BY audit_id DESC LIMIT 1",
        (action, assignment_id),
    ).fetchone()


def rest_between(conn):
    sc101_captain = assignments(conn, "SC101")[0]
    sc402_captain = assignments(conn, "SC402")[0]
    return db.from_ts(sc402_captain["duty_start"]) - db.from_ts(sc101_captain["duty_end"])


@pytest.mark.parametrize("minutes, expected_rest_minutes", [(20, 610), (30, 600)])
def test_delay_at_or_above_ten_hours_creates_no_conflict(dispatcher, conn, minutes, expected_rest_minutes):
    assert submit_disruption(dispatcher, conn, minutes=minutes).status_code == 303
    assert rest_between(conn) == timedelta(minutes=expected_rest_minutes)
    assert assignments(conn, "SC402")[0]["compliance_status"] == "LEGAL"
    assert alerts(conn) == []
    assert events(conn, "CrewConflict") == []


def test_ninety_minute_delay_shifts_both_duties_and_flags_elena_on_sc402(app, dispatcher, conn):
    before = assignments(conn, "SC101")
    assert submit_disruption(dispatcher, conn).status_code == 303
    changed_flight = flight(conn, "SC101")
    for old, new in zip(before, assignments(conn, "SC101")):
        assert new["assignment_id"] == old["assignment_id"]
        assert new["version"] == old["version"] + 1
        assert db.from_ts(new["duty_start"]) - db.from_ts(old["duty_start"]) == timedelta(minutes=90)
        assert db.from_ts(new["duty_end"]) - db.from_ts(old["duty_end"]) == timedelta(minutes=90)
        assert db.from_ts(changed_flight["estimated_departure"]) - db.from_ts(new["duty_start"]) == timedelta(hours=1)
        assert db.from_ts(new["duty_end"]) - db.from_ts(changed_flight["estimated_arrival"]) == timedelta(minutes=30)
        assert new["compliance_status"] == "LEGAL"

    assert rest_between(conn) == timedelta(hours=9)
    captain, first_officer = assignments(conn, "SC402")
    assert captain["full_name"] == "Elena Marlowe"
    assert captain["compliance_status"] == "CONFLICT"
    assert captain["ruleset_version"] == "P117-PROTO-0.1"
    assert first_officer["compliance_status"] == "LEGAL"
    alert, = alerts(conn)
    assert alert["target_role"] == "CREW_SCHEDULER"
    assert alert["assignment_id"] == captain["assignment_id"]
    assert alert["flight_id"] == captain["flight_id"]
    assert alert["alert_status"] == "OPEN"
    assert "Elena Marlowe has 9 hours of rest before SC402 captain duty" in alert["message"]
    assert "At least 10 hours" in alert["message"]

    scheduler = app.test_client()
    assert sign_in(scheduler, *SCHEDULER).status_code == 302
    page = scheduler.get("/crew").get_data(as_text=True)
    assert 'class="status status-conflict">Conflict' in page


def test_shift_and_conflict_events_and_audit_share_the_flight_change_correlation(dispatcher, conn):
    assert submit_disruption(dispatcher, conn).status_code == 303
    flight_change, = events(conn, "FlightChanged")
    conflict, = events(conn, "CrewConflict")
    alert, = alerts(conn)
    captain = assignments(conn, "SC402")[0]
    shifted_duties = {row["assignment_id"]: row for row in assignments(conn, "SC101")}
    shifts = events(conn, "CrewAssignmentChanged")
    assert {event["aggregate_id"] for event in shifts} == shifted_duties.keys()
    assert conflict["event_id"] == alert["event_id"]
    assert conflict["aggregate_id"] == captain["assignment_id"]
    assert conflict["aggregate_version"] == captain["version"]
    assert flight_change["published_at"] is not None
    payload = json.loads(conflict["payload"])
    assert payload["rest_seconds"] == 9 * 3600
    assert payload["required_rest_seconds"] == 10 * 3600
    assert payload["previous_assignment_id"] == assignments(conn, "SC101")[0]["assignment_id"]
    assert payload["reason"] == "insufficient_rest"

    actions = {"CrewConflict": "CREW_REST_CONFLICT", "CrewAssignmentChanged": "CREW_DUTY_SHIFTED"}
    for event in [conflict, *shifts]:
        audit = audit_entry(conn, actions[event["event_type"]], event["aggregate_id"])
        payload = json.loads(event["payload"])
        assert event["source_service"] == "crew"
        assert event["aggregate_type"] == "crew_assignment"
        assert event["correlation_id"] == audit["correlation_id"] == flight_change["correlation_id"]
        assert payload["source_flight_event_id"] == flight_change["event_id"]
        assert payload["actor_user_id"] == audit["actor_user_id"]
        assert audit["actor_label"] == DISPATCHER[0]
        assert audit["outcome"] == "SUCCESS"
        assert json.loads(audit["detail"]) == payload


def test_repeated_and_revised_delays_reuse_the_open_alert_and_shift_from_schedule(dispatcher, conn):
    assert submit_disruption(dispatcher, conn).status_code == 303
    initial_alert, = alerts(conn)
    initial_duties = assignments(conn, "SC101")
    assert submit_disruption(dispatcher, conn).status_code == 303
    assert len(events(conn, "FlightChanged")) == 1
    assert submit_disruption(dispatcher, conn, reason="Ground hold").status_code == 303
    assert len(events(conn, "FlightChanged")) == 2
    assert len(events(conn, "CrewConflict")) == 1
    assert dict(alerts(conn)[0]) == dict(initial_alert)
    assert [dict(row) for row in assignments(conn, "SC101")] == [dict(row) for row in initial_duties]

    assert submit_disruption(dispatcher, conn, minutes=100).status_code == 303
    revised_alert, = alerts(conn)
    assert revised_alert["alert_id"] == initial_alert["alert_id"]
    assert revised_alert["event_id"] != initial_alert["event_id"]
    assert "8 hours 50 minutes" in revised_alert["message"]
    assert rest_between(conn) == timedelta(hours=8, minutes=50)
    assert len(events(conn, "CrewConflict")) == 2
    for initial, revised in zip(initial_duties, assignments(conn, "SC101")):
        assert db.from_ts(revised["duty_start"]) - db.from_ts(initial["duty_start"]) == timedelta(minutes=10)
        assert db.from_ts(revised["duty_end"]) - db.from_ts(initial["duty_end"]) == timedelta(minutes=10)


def test_shorter_delay_clears_conflict_and_retains_alert_history(dispatcher, conn):
    assert submit_disruption(dispatcher, conn).status_code == 303
    original_alert, = alerts(conn)
    assert submit_disruption(dispatcher, conn, minutes=30).status_code == 303
    assert rest_between(conn) == timedelta(hours=10)
    assignment = assignments(conn, "SC402")[0]
    assert assignment["compliance_status"] == "LEGAL"
    resolved, = alerts(conn)
    assert resolved["alert_id"] == original_alert["alert_id"]
    assert resolved["alert_status"] == "RESOLVED"
    assert resolved["resolved_at"] is not None
    audit = audit_entry(conn, "CREW_REST_CONFLICT_CLEARED", assignment["assignment_id"])
    assert resolved["resolved_by"] == audit["actor_user_id"]
    assert json.loads(audit["detail"])["reason"] == "rest_restored"
    clearance = next(event for event in events(conn, "CrewAssignmentChanged")
                     if event["aggregate_id"] == assignment["assignment_id"])
    assert clearance["correlation_id"] == audit["correlation_id"] == events(conn, "FlightChanged")[-1]["correlation_id"]

    assert submit_disruption(dispatcher, conn).status_code == 303
    historical, reopened = alerts(conn)
    assert historical["alert_status"] == "RESOLVED"
    assert reopened["alert_status"] == "OPEN"
    assert reopened["assignment_id"] == historical["assignment_id"]


def test_overlapping_estimates_flag_the_downstream_scheduled_assignment(dispatcher, conn):
    assert submit_disruption(dispatcher, conn, minutes=720).status_code == 303
    assert rest_between(conn) == -timedelta(hours=1, minutes=30)
    alert, = alerts(conn)
    assert alert["assignment_id"] == assignments(conn, "SC402")[0]["assignment_id"]
    assert "1 hour 30 minutes before release from SC101" in alert["message"]
    conflict, = events(conn, "CrewConflict")
    assert json.loads(conflict["payload"])["rest_seconds"] == -5400


@pytest.mark.parametrize("replay", [True, False], ids=["same-delay", "delay-next-flight"])
def test_delay_rechecks_duties_saved_by_stage_three(dispatcher, conn, monkeypatch, replay):
    with monkeypatch.context() as stage_three:
        stage_three.setattr(crew_rest, "reconcile_flight_change", lambda *args, **kwargs: None)
        assert submit_disruption(dispatcher, conn).status_code == 303
    assert rest_between(conn) == timedelta(hours=10, minutes=30)
    assert alerts(conn) == []

    if replay:
        assert submit_disruption(dispatcher, conn).status_code == 303
        assert len(events(conn, "FlightChanged")) == 1
        assert conn.execute("SELECT COUNT(*) FROM notification").fetchone()[0] == 58
        expected_rest = timedelta(hours=9)
    else:
        assert submit_disruption(dispatcher, conn, "SC402", minutes=15).status_code == 303
        expected_rest = timedelta(hours=9, minutes=15)

    assert rest_between(conn) == expected_rest
    alert, = alerts(conn)
    assert alert["assignment_id"] == assignments(conn, "SC402")[0]["assignment_id"]


@pytest.mark.parametrize("cancelled_flight", ["SC101", "SC402"])
def test_cancelling_either_flight_closes_the_alert(dispatcher, conn, cancelled_flight):
    assert submit_disruption(dispatcher, conn).status_code == 303
    assert submit_disruption(dispatcher, conn, cancelled_flight, status="CANCELLED").status_code == 303
    assert flight(conn, cancelled_flight)["flight_status"] == "CANCELLED"
    assert {duty["assignment_status"] for duty in assignments(conn, cancelled_flight)} == {"CANCELLED"}
    resolved, = alerts(conn)
    assert resolved["alert_status"] == "RESOLVED"
    assert resolved["resolved_at"] is not None
    target = assignments(conn, "SC402")[0]
    if cancelled_flight == "SC101":
        assert target["assignment_status"] == "ACTIVE"
        assert target["compliance_status"] == "LEGAL"
        action, reason = "CREW_REST_CONFLICT_CLEARED", "rest_restored"
    else:
        assert target["assignment_status"] == "CANCELLED"
        action, reason = "CREW_DUTY_CANCELLED", "flight_cancelled"
    audit = audit_entry(conn, action, target["assignment_id"])
    assert json.loads(audit["detail"])["reason"] == reason
    assert audit["actor_user_id"] == resolved["resolved_by"]
    assert audit["correlation_id"] == events(conn, "FlightChanged")[-1]["correlation_id"]


def test_crew_alert_write_failure_rolls_back_the_whole_disruption(dispatcher, conn):
    before = {number: [dict(row) for row in assignments(conn, number)] for number in ("SC101", "SC402")}
    conn.execute(
        """CREATE TRIGGER test_fail_rest_alert BEFORE INSERT ON ops_alert
           BEGIN SELECT RAISE(ABORT, 'simulated alert write failure'); END"""
    )
    response = submit_disruption(dispatcher, conn)
    assert response.status_code == 500
    assert "Nothing was changed" in response.get_data(as_text=True)
    assert flight(conn, "SC101")["flight_status"] == "ON_TIME"
    for number, duties in before.items():
        assert [dict(row) for row in assignments(conn, number)] == duties
    assert conn.execute("SELECT COUNT(*) FROM operational_event").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM notification").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM booking_reference WHERE booking_status = 'DISRUPTED'").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE action LIKE 'CREW_%'").fetchone()[0] == 0
    assert alerts(conn) == []
