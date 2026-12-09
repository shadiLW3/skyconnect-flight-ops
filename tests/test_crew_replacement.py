"""Exercise replacement rules, scheduler confirmation and dispatch escalation."""
import json
import re
from datetime import timedelta

import pytest

from app import crew_eligibility, crew_rest, db, seed
from test_auth import DISPATCHER, PASSENGER, SCHEDULER, csrf, sign_in
from test_crew_rest import alerts, assignments, audit_entry, events, submit_disruption


def crew_id(key):
    return seed.stable_id("crew", key)


def set_availability(conn, key, availability):
    conn.execute("UPDATE crew_member SET availability = ? WHERE crew_id = ?", (availability, crew_id(key)))


def create_sc402_conflict(app, conn):
    dispatch = app.test_client()
    assert sign_in(dispatch, *DISPATCHER).status_code == 302
    assert submit_disruption(dispatch, conn).status_code == 303
    alert = next(row for row in alerts(conn) if row["flight_id"] == seed.stable_id("flight", "SC402"))
    return dispatch, alert


@pytest.fixture
def scenario(app, conn):
    dispatch, alert = create_sc402_conflict(app, conn)
    scheduler = app.test_client()
    assert sign_in(scheduler, *SCHEDULER).status_code == 302
    return dispatch, scheduler, f"/crew/conflicts/{alert['alert_id']}", alert


def review(client, path):
    response = client.get(path)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    fields = dict(re.findall(r'type="hidden" name="([^"]+)" value="([^"]*)"', page))
    return page, fields


def confirm(client, path, fields, key="C2", **extra):
    return client.post(path + "/replace", data={**fields, "candidate_id": crew_id(key), **extra})


def candidates(conn, alert):
    target = crew_rest.conflict(conn, alert["alert_id"])
    return {pilot.full_name: pilot for pilot in crew_eligibility.evaluate_candidates(conn, target)}


def add_duty(conn, key, number, report, release, *, status="ON_TIME", delay=timedelta(0)):
    departure = report + timedelta(hours=1)
    arrival = release - timedelta(minutes=30)
    flight_id = db.new_id()
    conn.execute(
        """INSERT INTO flight (flight_id, flight_number, origin, destination, aircraft_type,
               scheduled_departure, scheduled_arrival, estimated_departure, estimated_arrival,
               flight_status, delay_reason, updated_at) VALUES (?, ?, 'ATL', 'MIA', 'E175', ?, ?, ?, ?, ?, ?, ?)""",
        (flight_id, number, db.to_ts(departure), db.to_ts(arrival), db.to_ts(departure + delay),
         db.to_ts(arrival + delay), status, "Weather" if delay else None, db.now_ts()),
    )
    conn.execute(
        """INSERT INTO crew_assignment (assignment_id, flight_id, crew_id, duty_start, duty_end,
           assigned_role, compliance_status, ruleset_version, assigned_by, assigned_at)
           VALUES (?, ?, ?, ?, ?, 'CAPTAIN', 'LEGAL', ?, ?, ?)""",
        (db.new_id(), flight_id, crew_id(key), db.to_ts(report), db.to_ts(release),
         crew_eligibility.RULESET_VERSION, seed.stable_id("user", "scheduler"), db.now_ts()),
    )


def gaps(conn):
    return conn.execute("SELECT * FROM ops_alert WHERE alert_type = 'CREW_GAP' ORDER BY rowid").fetchall()


def reassignment_events(conn):
    return [row for row in events(conn, "CrewAssignmentChanged")
            if json.loads(row["payload"])["reason"] == "resolve_rest_conflict"]


def assert_original_active(conn):
    captain, first_officer = assignments(conn, "SC402")
    assert captain["full_name"] == "Elena Marlowe"
    assert captain["assignment_status"] == "ACTIVE"
    assert captain["compliance_status"] == "CONFLICT"
    assert first_officer["assignment_status"] == "ACTIVE"
    assert reassignment_events(conn) == []


def test_seeded_replacements_use_real_rules_and_only_tomas_is_selectable(scenario, conn):
    _, scheduler, path, alert = scenario
    result = candidates(conn, alert)
    assert len(result) == len(seed.CREW) - 1
    assert "Elena Marlowe" not in result
    assert [pilot.full_name for pilot in result.values() if pilot.eligible] == ["Tomas Ibarra"]
    expected = {
        "Priya Nand": "Only 4 hours of rest after SC212.",
        "Marcus Oyelaran": "Not rated on the E175",
        "Hannah Lindqvist": "Pilot is on leave.",
        "Victor Asante": "Only 7 hours 30 minutes of rest after SC103.",
        "Ingrid Solheim": "Only 4 hours 30 minutes of rest after SC105.",
        "Diego Fontana": "Only 1 hour 30 minutes of rest after SC107.",
        "Mei Tanaka": "Only 8 hours 30 minutes of rest after SC210.",
        "Owen Gallagher": "Only 8 hours of rest after SC330.",
        "Amara Diallo": "Already assigned to SC402.",
    }
    assert path in scheduler.get("/crew").get_data(as_text=True)
    page, _ = review(scheduler, path)
    assert re.findall(r'name="candidate_id" value="([^"]+)"', page) == [crew_id("C2")]
    assert "9 hours of rest before SC402 captain duty" in page
    for name, reason in expected.items():
        assert not result[name].eligible
        assert any(reason in item for item in result[name].reasons)
        assert name in page and reason in page
    for name in {pilot[1] for pilot in seed.CREW if pilot[2] == "FIRST_OFFICER"}:
        assert "Rank does not match the captain seat." in result[name].reasons


def test_roster_summarizes_open_conflict_and_offers_review_only_before_report(scenario, conn, monkeypatch):
    _, scheduler, path, alert = scenario
    page = scheduler.get("/crew").get_data(as_text=True)
    summary = page.split('aria-labelledby="crew-conflicts"', 1)[1].split('</section>', 1)[0]
    assert "SC402 · ATL → MIA" in summary
    assert "<dd>Elena Marlowe</dd>" in summary and "<dd>Captain</dd>" in summary
    assert "<dt>Actual rest</dt><dd>9 hours</dd>" in summary
    assert "<dt>Required rest</dt><dd>10 hours</dd>" in summary
    assert "Open conflict" in summary and path in summary

    report, _ = crew_eligibility.flight_duty(crew_rest.conflict(conn, alert["alert_id"]))
    monkeypatch.setattr("app.crew.now_ts", lambda: db.to_ts(report))
    page = scheduler.get("/crew").get_data(as_text=True)
    assert "Open conflict" in page and path not in page
    assert "This assignment is no longer open for reassignment." in page


@pytest.mark.parametrize("key, reason", [
    ("C3", "Only 4 hours of rest after SC212"),
    ("C4", "Not rated on the E175"),
    ("C5", "Pilot is on leave"),
    ("F2", "Already assigned to SC402"),
    ("F3", "Rank does not match the captain seat"),
])
def test_rejects_ineligible_pilot_at_confirmation(scenario, conn, key, reason):
    _, scheduler, path, alert = scenario
    _, fields = review(scheduler, path)
    response = confirm(scheduler, path, fields, key)
    assert response.status_code == 303 and response.location == path
    assert_original_active(conn)
    denied = audit_entry(conn, "CREW_REASSIGNMENT_DENIED", alert["alert_id"])
    assert denied["outcome"] == "DENIED"
    assert json.loads(denied["detail"])["reason"] == "candidate_ineligible"
    assert any(reason in item for item in json.loads(denied["detail"])["ineligibility"])


@pytest.mark.parametrize("side, gap_minutes, expected", [
    ("before", 600, None), ("before", 599, "9 hours 59 minutes of rest after SC900"),
    ("after", 600, None), ("after", 599, "9 hours 59 minutes of rest before SC900"),
    ("after", -30, "Duty overlaps SC900"),
])
def test_replacement_rest_on_both_sides_of_the_proposed_duty(scenario, conn, side, gap_minutes, expected):
    _, _, _, alert = scenario
    target = crew_rest.conflict(conn, alert["alert_id"])
    report, release = crew_eligibility.flight_duty(target)
    gap = timedelta(minutes=gap_minutes)
    if side == "before":
        earlier_release = report - gap
        add_duty(conn, "C2", "SC900", earlier_release - timedelta(hours=3), earlier_release, status="DEPARTED")
    else:
        later_report = release + gap
        add_duty(conn, "C2", "SC900", later_report, later_report + timedelta(hours=3))

    result = candidates(conn, alert)["Tomas Ibarra"]
    assert result.eligible == (expected is None)
    if expected:
        assert any(expected in reason for reason in result.reasons)


def test_candidate_recheck_uses_estimates_when_stored_duty_is_stale(scenario, conn):
    _, _, _, alert = scenario
    report, _ = crew_eligibility.flight_duty(crew_rest.conflict(conn, alert["alert_id"]))
    earlier_release = report - timedelta(hours=10)
    add_duty(conn, "C2", "SC900", earlier_release - timedelta(hours=3), earlier_release,
             status="DELAYED", delay=timedelta(minutes=40))
    assert "Only 9 hours 20 minutes of rest after SC900." in candidates(conn, alert)["Tomas Ibarra"].reasons[0]


def test_reordered_duties_report_the_rest_problem_without_claiming_overlap(scenario, conn):
    _, _, _, alert = scenario
    target = crew_rest.conflict(conn, alert["alert_id"])
    report, _ = crew_eligibility.flight_duty(target)
    add_duty(conn, "C2", "SC900", report + timedelta(hours=2), report + timedelta(hours=5))
    # The following scheduled duty now ends before the delayed flight's report time.
    conn.execute(
        """UPDATE flight SET flight_status = 'DELAYED', delay_reason = 'Weather',
           estimated_departure = ?, estimated_arrival = ? WHERE flight_id = ?""",
        (db.to_ts(db.from_ts(target["estimated_departure"]) + timedelta(hours=6)),
         db.to_ts(db.from_ts(target["estimated_arrival"]) + timedelta(hours=6)), target["flight_id"]),
    )
    reasons = candidates(conn, alert)["Tomas Ibarra"].reasons
    assert reasons == ("Report for SC900 is before release from the proposed duty.",)


def test_replacement_resolves_the_conflict_and_gap_and_records_the_change(app, conn):
    set_availability(conn, "C2", "ON_LEAVE")
    dispatch, alert = create_sc402_conflict(app, conn)
    gap, = gaps(conn)
    set_availability(conn, "C2", "AVAILABLE")
    scheduler = app.test_client()
    assert sign_in(scheduler, *SCHEDULER).status_code == 302
    path = f"/crew/conflicts/{alert['alert_id']}"
    _, fields = review(scheduler, path)

    response = confirm(scheduler, path, fields)
    assert response.status_code == 303 and response.location == "/crew"
    roster = scheduler.get("/crew").get_data(as_text=True)
    assert "Replacement assigned" in roster and "Tomas Ibarra" in roster
    duties = {duty["full_name"]: duty for duty in assignments(conn, "SC402")}
    original, replacement = duties["Elena Marlowe"], duties["Tomas Ibarra"]
    assert original["assignment_status"] == "REPLACED"
    assert replacement["assignment_status"] == "ACTIVE" and replacement["compliance_status"] == "LEGAL"
    assert replacement["assigned_role"] == "CAPTAIN"
    assert replacement["ruleset_version"] == crew_eligibility.RULESET_VERSION
    assert replacement["assigned_by"] == seed.stable_id("user", "scheduler")
    assert (replacement["duty_start"], replacement["duty_end"]) == (original["duty_start"], original["duty_end"])
    assert alerts(conn)[0]["alert_status"] == gaps(conn)[0]["alert_status"] == "RESOLVED"
    assert alerts(conn)[0]["resolved_by"] == gaps(conn)[0]["resolved_by"] == replacement["assigned_by"]

    event, = reassignment_events(conn)
    payload = json.loads(event["payload"])
    audit = audit_entry(conn, "CREW_REASSIGNED", original["assignment_id"])
    gap_audit = audit_entry(conn, "CREW_GAP_CLEARED", gap["alert_id"])
    assert event["aggregate_id"] == original["assignment_id"] and event["aggregate_version"] == original["version"]
    assert payload["old_assignment_id"] == original["assignment_id"] and payload["old_crew_id"] == crew_id("C1")
    assert payload["new_assignment_id"] == replacement["assignment_id"] and payload["new_crew_id"] == crew_id("C2")
    assert payload["assigned_at"] == replacement["assigned_at"]
    assert payload["actor_user_id"] == audit["actor_user_id"] == replacement["assigned_by"]
    assert json.loads(audit["detail"]) == payload
    assert event["correlation_id"] == audit["correlation_id"] == gap_audit["correlation_id"]
    assert json.loads(gap_audit["detail"])["reason"] == "replacement_assigned"

    sc402_row = dispatch.get("/ops").get_data(as_text=True).split('<th scope="row">SC402</th>')[1].split("</tr>")[0]
    assert "Capt. Tomas Ibarra" in sc402_row and "Legal" in sc402_row
    assert "Elena Marlowe" not in sc402_row


def test_confirm_rechecks_original_pilots_following_duty(app, conn):
    sc402 = assignments(conn, "SC402")[0]
    following_report = db.from_ts(sc402["duty_end"]) + timedelta(hours=4)
    add_duty(conn, "C1", "SC900", following_report, following_report + timedelta(hours=3))
    _, alert = create_sc402_conflict(app, conn)
    assert assignments(conn, "SC900")[0]["compliance_status"] == "CONFLICT"
    scheduler = app.test_client()
    assert sign_in(scheduler, *SCHEDULER).status_code == 302
    path = f"/crew/conflicts/{alert['alert_id']}"
    _, fields = review(scheduler, path)
    assert confirm(scheduler, path, fields).status_code == 303
    assert assignments(conn, "SC900")[0]["compliance_status"] == "LEGAL"
    assert all(row["alert_status"] == "RESOLVED" for row in alerts(conn))


def test_reassignment_can_trigger_a_gap_for_a_different_open_conflict(app, conn):
    for key in ("C1", "C6", "C7", "C8", "C9", "C10"):
        set_availability(conn, key, "ON_LEAVE")
    sc402 = assignments(conn, "SC402")[0]
    other_report = db.from_ts(sc402["duty_start"]) + timedelta(hours=4)
    add_duty(conn, "C3", "SC900", other_report, other_report + timedelta(hours=3))
    dispatch, alert = create_sc402_conflict(app, conn)
    assert submit_disruption(dispatch, conn, "SC212", minutes=20).status_code == 303
    assert len(alerts(conn)) == 2 and gaps(conn) == []
    scheduler = app.test_client()
    assert sign_in(scheduler, *SCHEDULER).status_code == 302
    path = f"/crew/conflicts/{alert['alert_id']}"
    _, fields = review(scheduler, path)
    assert confirm(scheduler, path, fields).status_code == 303
    assert len(reassignment_events(conn)) == 1
    gap, = gaps(conn)
    assert gap["assignment_id"] == assignments(conn, "SC900")[0]["assignment_id"]
    assert gap["alert_status"] == "OPEN"


@pytest.mark.parametrize("credentials, home", [(DISPATCHER, "/ops"), (PASSENGER, "/trips")])
def test_review_and_confirmation_are_restricted_to_crew_schedulers(app, scenario, conn, credentials, home):
    _, scheduler, path, _ = scenario
    _, fields = review(scheduler, path)
    visitor = app.test_client()
    assert sign_in(visitor, *credentials).status_code == 302
    assert visitor.get(path).status_code == 403
    assert confirm(visitor, path, {**fields, "csrf_token": csrf(visitor, home)}).status_code == 403
    assert_original_active(conn)
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE action = 'ACCESS_DENIED'").fetchone()[0] == 2


@pytest.mark.parametrize("token", [None, "invalid", "inválid"])
def test_confirmation_requires_csrf(scenario, conn, token):
    _, scheduler, path, _ = scenario
    _, fields = review(scheduler, path)
    fields.pop("csrf_token")
    if token is not None:
        fields["csrf_token"] = token
    assert confirm(scheduler, path, fields).status_code == 400
    assert_original_active(conn)


@pytest.mark.parametrize("candidate_id", [None, "forged", "00000000-0000-4000-8000-000000000000", crew_id("C1")])
def test_confirmation_rejects_manipulated_candidate_ids(scenario, conn, candidate_id):
    _, scheduler, path, alert = scenario
    _, fields = review(scheduler, path)
    assert confirm(scheduler, path, fields, candidate_id=candidate_id).status_code == 303
    assert_original_active(conn)
    denied = audit_entry(conn, "CREW_REASSIGNMENT_DENIED", alert["alert_id"])
    assert json.loads(denied["detail"])["reason"] == "invalid_candidate"


def test_availability_can_change_after_review_and_confirmation_escalates_gap(scenario, conn):
    dispatch, scheduler, path, alert = scenario
    _, fields = review(scheduler, path)
    set_availability(conn, "C2", "SICK")
    assert confirm(scheduler, path, fields).status_code == 303
    assert_original_active(conn)
    assert alerts(conn)[0]["alert_status"] == "OPEN"
    gap, = gaps(conn)
    assert gap["target_role"] == "DISPATCHER" and gap["assignment_id"] == alert["assignment_id"]
    assert gap["alert_status"] == "OPEN"
    assert "SC402 captain coverage gap" in dispatch.get("/ops").get_data(as_text=True)


def test_confirmation_rejects_stale_assignment_revision(scenario, conn):
    dispatch, scheduler, path, alert = scenario
    _, fields = review(scheduler, path)
    assert submit_disruption(dispatch, conn, "SC402", minutes=15).status_code == 303
    assert confirm(scheduler, path, fields).status_code == 303
    assert_original_active(conn)
    denied = audit_entry(conn, "CREW_REASSIGNMENT_DENIED", alert["alert_id"])
    assert json.loads(denied["detail"])["reason"] == "stale_review"
    _, fresh = review(scheduler, path)
    assert confirm(scheduler, path, fresh).location == "/crew"
    assert len(reassignment_events(conn)) == 1


def test_repeated_confirmation_keeps_one_replacement(scenario, conn):
    _, scheduler, path, alert = scenario
    _, fields = review(scheduler, path)
    assert confirm(scheduler, path, fields).status_code == 303
    assert confirm(scheduler, path, fields).status_code == 303
    assert len(reassignment_events(conn)) == 1
    assert len(assignments(conn, "SC402")) == 3
    denied = audit_entry(conn, "CREW_REASSIGNMENT_DENIED", alert["alert_id"])
    assert json.loads(denied["detail"])["reason"] == "assignment_closed"


def test_cancelled_flight_cannot_be_reassigned(scenario, conn):
    dispatch, scheduler, path, alert = scenario
    _, fields = review(scheduler, path)
    assert submit_disruption(dispatch, conn, "SC402", status="CANCELLED").status_code == 303
    assert confirm(scheduler, path, fields).location == "/crew"
    assert {duty["assignment_status"] for duty in assignments(conn, "SC402")} == {"CANCELLED"}
    assert reassignment_events(conn) == []
    denied = audit_entry(conn, "CREW_REASSIGNMENT_DENIED", alert["alert_id"])
    assert json.loads(denied["detail"])["reason"] == "assignment_closed"


def test_cutoff_uses_the_current_duty_report_time(scenario, conn, monkeypatch):
    _, scheduler, path, alert = scenario
    _, fields = review(scheduler, path)
    target = crew_rest.conflict(conn, alert["alert_id"])
    report, _ = crew_eligibility.flight_duty(target)
    monkeypatch.setattr("app.crew.now_ts", lambda: db.to_ts(report))
    assert confirm(scheduler, path, fields).location == "/crew"
    assert_original_active(conn)


def test_no_candidate_escalates_once_and_availability_clears_gap(app, conn):
    set_availability(conn, "C2", "ON_LEAVE")
    dispatch, alert = create_sc402_conflict(app, conn)
    assert gaps(conn)[0]["event_id"] == alert["event_id"]
    assert submit_disruption(dispatch, conn).status_code == 303
    assert submit_disruption(dispatch, conn, minutes=100).status_code == 303
    gap, = gaps(conn)
    assert gap["event_id"] == alerts(conn)[0]["event_id"]
    escalated = audit_entry(conn, "CREW_GAP_ESCALATED", gap["alert_id"])
    assert json.loads(escalated["detail"])["reason"] == "no_eligible_replacement"
    assert alerts(conn)[0]["alert_status"] == "OPEN"
    assert_original_active(conn)

    set_availability(conn, "C2", "AVAILABLE")
    assert submit_disruption(dispatch, conn, minutes=100).status_code == 303
    resolved, = gaps(conn)
    assert resolved["alert_id"] == gap["alert_id"] and resolved["alert_status"] == "RESOLVED"
    assert alerts(conn)[0]["alert_status"] == "OPEN"
    assert "Open crew coverage gaps" not in dispatch.get("/ops").get_data(as_text=True)
    cleared = audit_entry(conn, "CREW_GAP_CLEARED", gap["alert_id"])
    assert json.loads(cleared["detail"])["reason"] == "replacement_available"


def test_cancelling_a_candidates_other_duty_clears_gap(app, conn):
    set_availability(conn, "C2", "ON_LEAVE")
    dispatch, alert = create_sc402_conflict(app, conn)
    assert gaps(conn)[0]["alert_status"] == "OPEN"
    scheduler = app.test_client()
    assert sign_in(scheduler, *SCHEDULER).status_code == 302
    path = f"/crew/conflicts/{alert['alert_id']}"
    page, _ = review(scheduler, path)
    assert "No eligible replacements are available" in page and 'name="candidate_id"' not in page

    assert submit_disruption(dispatch, conn, "SC212", status="CANCELLED").status_code == 303
    assert gaps(conn)[0]["alert_status"] == "RESOLVED"
    assert_original_active(conn)
    page, _ = review(scheduler, path)
    assert re.findall(r'name="candidate_id" value="([^"]+)"', page) == [crew_id("C3")]


@pytest.mark.parametrize("number, status, expected", [
    ("SC101", "DELAYED", "rest_restored"),
    ("SC101", "CANCELLED", "rest_restored"),
    ("SC402", "CANCELLED", "flight_cancelled"),
])
def test_restoration_or_cancellation_closes_escalation(app, conn, number, status, expected):
    set_availability(conn, "C2", "ON_LEAVE")
    dispatch, _ = create_sc402_conflict(app, conn)
    assert submit_disruption(dispatch, conn, number, minutes=20, status=status).status_code == 303
    gap, = gaps(conn)
    assert gap["alert_status"] == alerts(conn)[0]["alert_status"] == "RESOLVED"
    assert json.loads(audit_entry(conn, "CREW_GAP_CLEARED", gap["alert_id"])["detail"])["reason"] == expected


def test_reassignment_failure_rolls_back_seats_alerts_and_logs(app, conn):
    set_availability(conn, "C2", "ON_LEAVE")
    _, alert = create_sc402_conflict(app, conn)
    set_availability(conn, "C2", "AVAILABLE")
    scheduler = app.test_client()
    assert sign_in(scheduler, *SCHEDULER).status_code == 302
    path = f"/crew/conflicts/{alert['alert_id']}"
    _, fields = review(scheduler, path)
    before = [dict(row) for row in assignments(conn, "SC402")]
    conn.execute(
        """CREATE TRIGGER test_fail_reassignment_audit BEFORE INSERT ON audit_log
           WHEN NEW.action = 'CREW_REASSIGNED'
           BEGIN SELECT RAISE(ABORT, 'simulated reassignment audit failure'); END"""
    )
    response = confirm(scheduler, path, fields)
    assert response.status_code == 500 and "Nothing was changed" in response.get_data(as_text=True)
    assert [dict(row) for row in assignments(conn, "SC402")] == before
    assert_original_active(conn)
    assert gaps(conn)[0]["alert_status"] == alerts(conn)[0]["alert_status"] == "OPEN"
    assert audit_entry(conn, "CREW_GAP_CLEARED", gaps(conn)[0]["alert_id"]) is None
