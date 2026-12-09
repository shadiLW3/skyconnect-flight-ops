"""Stage 5 acceptance tests T01-T09, as listed in portfolio/08-testing.md.

Every test starts from a fresh copy of the synthetic database, signs in
through the real form with its own session, and sends the real anti-forgery
token. Nothing here touches the database the running app uses.
"""
import json
import logging
import time
import uuid

import pytest

from app import auth, db, seed
from test_auth import DISPATCHER, PASSENGER, SCHEDULER, csrf, sign_in
from test_auth_spec import business_state
from test_crew_replacement import confirm as confirm_replacement, review
from test_crew_rest import alerts, submit_disruption
from test_rebooking import confirm as confirm_rebooking, flight, passenger, trip

INTERNALS = ("Traceback", "sqlite3", "werkzeug", "IntegrityError", "OperationalError", "injected", ".py", "pbkdf2:")


def staff(app, credentials):
    client = app.test_client()
    assert sign_in(client, *credentials).status_code == 302
    return client


def seats(conn, number):
    return conn.execute("SELECT i.seats_sold FROM ext_seat_inventory i JOIN flight f USING (flight_id)"
                        " WHERE f.flight_number = ?", (number,)).fetchone()[0]


def actions(conn, action):
    return [json.loads(row["detail"]) for row in conn.execute(
        "SELECT detail FROM audit_log WHERE action = ? ORDER BY audit_id", (action,))]


def count(conn, table, where="1 = 1"):
    return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}").fetchone()[0]


def delay_sc101(app, conn, minutes=90):
    dispatcher = staff(app, DISPATCHER)
    assert submit_disruption(dispatcher, conn, minutes=minutes).status_code == 303
    return dispatcher


def fail_on(conn, name, timing_and_table, condition="1"):
    """Make the database itself refuse one particular write, as a full disk or
    a lost connection would, part-way through a transaction."""
    conn.execute(f"CREATE TRIGGER {name} {timing_and_table} WHEN {condition}"
                 " BEGIN SELECT RAISE(ABORT, 'injected storage failure'); END")


# ============================================ T01 successful login (functional)

@pytest.mark.parametrize("credentials, landing, heading, name", [
    (DISPATCHER, "/ops", "Operations dashboard", seed.DEMO_STAFF[0][4]),
    (SCHEDULER, "/crew", "Crew roster", seed.DEMO_STAFF[1][4]),
    (PASSENGER, "/trips", "My trips", "Avery Collins"),
])
def test_T01_each_role_signs_in_and_reaches_its_own_workspace(app, conn, credentials, landing, heading, name):
    client = app.test_client()
    response = sign_in(client, *credentials)
    assert response.status_code == 302 and response.headers["Location"] == landing
    page = client.get(landing)
    text = page.get_data(as_text=True)
    assert page.status_code == 200 and heading in text and name in text and "Sign out" in text
    assert count(conn, "user_session", "ended_at IS NULL") == 1
    assert count(conn, "audit_log", f"action = 'LOGIN_SUCCESS' AND actor_label = '{credentials[0]}'") == 1


# ============================================== T02 invalid login (functional)

def test_T02_wrong_passwords_are_refused_generically_and_the_fifth_locks_the_account(app, conn):
    client = app.test_client()
    for attempt in range(1, 6):
        response = sign_in(client, PASSENGER[0], f"wrong-password-{attempt}")
        assert response.status_code == 401
        assert auth.GENERIC_FAILURE in response.get_data(as_text=True)
    assert conn.execute("SELECT locked_until FROM app_user WHERE email = ?", (PASSENGER[0],)).fetchone()[0]

    locked = sign_in(client, *PASSENGER)                      # the right password cannot get past the lock
    assert locked.status_code == 401 and auth.GENERIC_FAILURE in locked.get_data(as_text=True)
    assert client.get("/trips").status_code == 302
    assert count(conn, "user_session") == 0

    reasons = [entry["reason"] for entry in actions(conn, "LOGIN_FAILED")]
    assert reasons == ["wrong_password"] * 5 + ["account_locked"]
    assert len(actions(conn, "ACCOUNT_LOCKED")) == 1 and actions(conn, "LOGIN_SUCCESS") == []
    assert sign_in(app.test_client(), *DISPATCHER).status_code == 302   # nobody else is affected


# ================================================ T03 main workflow (acceptance)

def test_T03_delay_notice_in_spanish_rebooking_and_boarding_pass(app, conn):
    dispatcher = staff(app, DISPATCHER)
    assert submit_disruption(dispatcher, conn, minutes=90, reason="Weather").status_code == 303
    dashboard = dispatcher.get("/ops").get_data(as_text=True)
    assert "SC101 delayed. Notified 58 of 58 passengers." in dashboard
    delayed = flight(conn, "SC101")
    assert delayed["flight_status"] == "DELAYED" and delayed["delay_reason"] == "Weather"
    assert (db.from_ts(delayed["estimated_departure"]) - db.from_ts(delayed["scheduled_departure"])).total_seconds() == 90 * 60

    lucia = passenger(app, "lucia.ferrer")
    trips = lucia.get("/trips").get_data(as_text=True)
    assert "El vuelo SC101 está retrasado" in trips and "Condiciones meteorológicas" in trips
    path = "/trips/" + trip(conn, "lucia.ferrer")["booking_id"]
    options = lucia.get(path).get_data(as_text=True)
    assert "SC103" in options and "SC105" in options and "SC107" not in options   # SC107 is full

    result = confirm_rebooking(lucia, path, flight(conn, "SC103")["flight_id"])
    assert "Rebooking confirmed" in result and "Boarding pass" in result and "BP-" in result
    booking = trip(conn, "lucia.ferrer")
    assert booking["flight_id"] == flight(conn, "SC103")["flight_id"] and booking["booking_status"] == "CONFIRMED"
    assert (seats(conn, "SC101"), seats(conn, "SC103")) == (57, 42)                # of 76 each
    record = conn.execute("SELECT * FROM rebooking").fetchall()
    assert len(record) == 1 and record[0]["transaction_status"] == "CONFIRMED" and record[0]["external_confirmation"]
    assert count(conn, "operational_event", "event_type = 'RebookingConfirmed'") == 1
    assert len(actions(conn, "FLIGHT_CHANGED")) == 1 and len(actions(conn, "REBOOKING_CONFIRMED")) == 1


# ================================================ T04 invalid input (functional)

BAD_DISRUPTIONS = {
    "minus ten minutes": ({"minutes": "-10"}, "1–1440 minutes", "minutes_out_of_range"),
    "zero minutes": ({"minutes": "0"}, "1–1440 minutes", "minutes_out_of_range"),
    "1441 minutes": ({"minutes": "1441"}, "1–1440 minutes", "minutes_out_of_range"),
    "letters": ({"minutes": "ninety"}, "whole number of minutes", "minutes_not_a_whole_number"),
    "a decimal": ({"minutes": "4.5"}, "whole number of minutes", "minutes_not_a_whole_number"),
    "digits from another script": ({"minutes": "４５"}, "whole number of minutes", "minutes_not_a_whole_number"),
    "a formula": ({"minutes": "45+45"}, "whole number of minutes", "minutes_not_a_whole_number"),
    "a plus sign": ({"minutes": "+90"}, "whole number of minutes", "minutes_not_a_whole_number"),
    "an underscore, which Python reads as 90": ({"minutes": "9_0"}, "whole number of minutes", "minutes_not_a_whole_number"),
    "no minutes": ({"minutes": ""}, "Enter the delay in minutes", "minutes_missing"),
    "blank reason": ({"reason": "   "}, "Enter a reason for the change", "reason_missing"),
    "no reason field": ({"reason": None}, "Enter a reason for the change", "reason_missing"),
    "reason too long": ({"reason": "x" * 161}, "160 characters or fewer", "reason_too_long"),
    "reason with a line break": ({"reason": "Weather\nSC103 cancelled"}, "plain text on one line", "reason_not_plain_text"),
    "an action that does not exist": ({"status": "DIVERTED"}, "Choose Delay or Cancel flight", "action_not_recognised"),
    "no action": ({"status": None}, "Choose Delay or Cancel flight", "action_not_recognised"),
}


@pytest.mark.parametrize("case", sorted(BAD_DISRUPTIONS))
def test_T04_an_invalid_delay_form_is_refused_with_a_specific_message_and_changes_nothing(app, conn, case):
    changed, message, code = BAD_DISRUPTIONS[case]
    dispatcher = staff(app, DISPATCHER)
    form = {"csrf_token": csrf(dispatcher, "/ops"), "status": "DELAYED", "minutes": "90", "reason": "Weather"}
    form.update(changed)
    form = {key: value for key, value in form.items() if value is not None}
    before = business_state(conn)

    response = dispatcher.post(f"/ops/{flight(conn, 'SC101')['flight_id']}/disruption", data=form)
    assert response.status_code == 303 and response.headers["Location"] == "/ops"
    page = dispatcher.get("/ops").get_data(as_text=True)
    assert message in page and "Notified" not in page
    assert business_state(conn) == before
    assert count(conn, "operational_event") == 0 and count(conn, "notification") == 0
    assert actions(conn, "FLIGHT_CHANGED") == []
    refusals = conn.execute("SELECT actor_label, entity_id, detail FROM audit_log WHERE action = 'FLIGHT_CHANGE_REFUSED'").fetchall()
    assert len(refusals) == 1 and refusals[0]["actor_label"] == DISPATCHER[0]
    assert code in json.loads(refusals[0]["detail"])["reasons"]
    typed = [value for value in changed.values() if value and value.strip()]
    assert not any(value in refusals[0]["detail"] for value in typed)   # what was typed is not kept


@pytest.mark.parametrize("minutes", ["1", "1440", " 45 "])
def test_T04_the_limits_themselves_are_accepted(app, conn, minutes):
    dispatcher = staff(app, DISPATCHER)
    assert submit_disruption(dispatcher, conn, minutes=minutes).status_code == 303
    delayed = flight(conn, "SC101")
    shift = db.from_ts(delayed["estimated_departure"]) - db.from_ts(delayed["scheduled_departure"])
    assert delayed["flight_status"] == "DELAYED" and shift.total_seconds() == int(minutes) * 60
    assert actions(conn, "FLIGHT_CHANGE_REFUSED") == []


def test_T04_every_problem_on_the_form_is_reported_at_once(app, conn):
    dispatcher = staff(app, DISPATCHER)
    dispatcher.post(f"/ops/{flight(conn, 'SC101')['flight_id']}/disruption",
                    data={"csrf_token": csrf(dispatcher, "/ops"), "status": "DELAYED", "minutes": "0", "reason": ""})
    page = dispatcher.get("/ops").get_data(as_text=True)
    assert "Enter a reason for the change" in page and "1–1440 minutes" in page
    assert actions(conn, "FLIGHT_CHANGE_REFUSED")[0]["reasons"] == ["reason_missing", "minutes_out_of_range"]


@pytest.mark.parametrize("altered, code", [
    (str(uuid.uuid4()), "flight_not_found"),
    ("not-a-flight-id", "flight_id_malformed"),
    ("1 OR 1=1", "flight_id_malformed"),
])
def test_T04_an_altered_flight_id_on_the_delay_form_is_refused_and_audited(app, conn, altered, code):
    dispatcher = staff(app, DISPATCHER)
    before = business_state(conn)
    response = dispatcher.post(f"/ops/{altered}/disruption", data={
        "csrf_token": csrf(dispatcher, "/ops"), "status": "DELAYED", "minutes": "90", "reason": "Weather"})
    assert response.status_code == 404 and "Page not found" in response.get_data(as_text=True)
    assert business_state(conn) == before and count(conn, "notification") == 0
    assert [entry["reasons"] for entry in actions(conn, "FLIGHT_CHANGE_REFUSED")] == [[code]]


def test_T04_a_stale_page_cannot_change_a_flight_that_is_already_cancelled(app, conn):
    dispatcher = staff(app, DISPATCHER)
    token = csrf(dispatcher, "/ops")                          # the page as it was before the cancellation
    path = f"/ops/{flight(conn, 'SC210')['flight_id']}/disruption"
    assert dispatcher.post(path, data={"csrf_token": token, "status": "CANCELLED", "reason": "Weather"}).status_code == 303
    before = business_state(conn)
    dispatcher.post(path, data={"csrf_token": token, "status": "DELAYED", "minutes": "30", "reason": "Late crew"})
    assert "Only upcoming, active flights" in dispatcher.get("/ops").get_data(as_text=True)
    assert business_state(conn) == before
    assert [entry["reasons"] for entry in actions(conn, "FLIGHT_CHANGE_REFUSED")] == [["flight_no_longer_active"]]


ALTERED_CHOICES = {
    "a flight on another route": (lambda conn: [flight(conn, "SC210")["flight_id"]], "no longer available", "flight_not_on_this_route"),
    "the delayed flight itself": (lambda conn: [flight(conn, "SC101")["flight_id"]], "no longer available", "flight_not_on_this_route"),
    "a flight that does not exist": (lambda conn: [str(uuid.uuid4())], "no longer available", "flight_not_on_this_route"),
    "text that is not an id": (lambda conn: ["SC103'; DROP TABLE flight;--"], "Choose one of the listed flights", "flight_choice_missing_or_malformed"),
    "nothing chosen": (lambda conn: [], "Choose one of the listed flights", "flight_choice_missing_or_malformed"),
    "two flights at once": (lambda conn: [flight(conn, "SC103")["flight_id"], flight(conn, "SC105")["flight_id"]],
                            "Choose one of the listed flights", "flight_choice_missing_or_malformed"),
}


@pytest.mark.parametrize("case", sorted(ALTERED_CHOICES))
def test_T04_an_altered_flight_choice_on_the_rebooking_form_is_refused(app, conn, case):
    choose, message, code = ALTERED_CHOICES[case]
    delay_sc101(app, conn)
    lucia = passenger(app, "lucia.ferrer")
    path = "/trips/" + trip(conn, "lucia.ferrer")["booking_id"]
    before = business_state(conn)
    response = lucia.post(path + "/rebook", data={"csrf_token": csrf(lucia, path), "flight_id": choose(conn)},
                          follow_redirects=True)
    page = response.get_data(as_text=True)
    assert response.status_code == 200 and message in page and "Rebooking confirmed" not in page
    assert business_state(conn) == before
    assert count(conn, "operational_event", "event_type = 'RebookingConfirmed'") == 0
    assert [entry["reason"] for entry in actions(conn, "REBOOKING_REFUSED")] == [code]
    assert count(conn, "flight") == len(seed.FLIGHTS)


def test_T04_a_full_flight_slipped_into_the_form_is_refused_by_the_seat_check(app, conn):
    delay_sc101(app, conn)
    lucia = passenger(app, "lucia.ferrer")
    path = "/trips/" + trip(conn, "lucia.ferrer")["booking_id"]
    booking, sold = dict(trip(conn, "lucia.ferrer")), seats(conn, "SC107")
    page = confirm_rebooking(lucia, path, flight(conn, "SC107")["flight_id"])   # SC107 is never offered: it is full
    assert "no longer available" in page and "Rebooking confirmed" not in page
    assert dict(trip(conn, "lucia.ferrer")) == booking and seats(conn, "SC107") == sold == 76
    attempt = conn.execute("SELECT transaction_status, external_confirmation FROM rebooking").fetchall()
    assert [tuple(row) for row in attempt] == [("FAILED", None)]


@pytest.mark.parametrize("case, candidates, message", [
    ("nobody chosen", [], "Choose one replacement pilot"),
    ("text that is not an id", ["Tomas Ibarra"], "Choose one replacement pilot"),
    ("a pilot who does not exist", [str(uuid.uuid4())], "unavailable for this assignment"),
    ("a pilot the page did not offer", [seed.stable_id("crew", "C4")], "unavailable for this assignment"),
    ("two pilots at once", [seed.stable_id("crew", "C2"), seed.stable_id("crew", "C4")], "Choose one replacement pilot"),
])
def test_T04_an_altered_pilot_choice_on_the_replacement_form_is_refused(app, conn, case, candidates, message):
    delay_sc101(app, conn)
    scheduler = staff(app, SCHEDULER)
    alert = next(row for row in alerts(conn) if row["flight_id"] == seed.stable_id("flight", "SC402"))
    path = f"/crew/conflicts/{alert['alert_id']}"
    _, fields = review(scheduler, path)
    fields["candidate_id"] = candidates
    before = business_state(conn)
    response = scheduler.post(path + "/replace", data=fields, follow_redirects=True)
    assert response.status_code == 200 and message in response.get_data(as_text=True)
    assert business_state(conn) == before
    assert len(actions(conn, "CREW_REASSIGNMENT_DENIED")) == 1 and actions(conn, "CREW_REASSIGNED") == []


# ========================================== T05 database transaction (functional)

def test_T05_a_rebooking_writes_the_booking_both_seat_counts_and_the_record_together(app, conn):
    delay_sc101(app, conn)
    lucia = passenger(app, "lucia.ferrer")
    path = "/trips/" + trip(conn, "lucia.ferrer")["booking_id"]
    before = (seats(conn, "SC101"), seats(conn, "SC103"))
    assert "Rebooking confirmed" in confirm_rebooking(lucia, path, flight(conn, "SC103")["flight_id"])

    booking, record = trip(conn, "lucia.ferrer"), conn.execute("SELECT * FROM rebooking").fetchone()
    assert (seats(conn, "SC101"), seats(conn, "SC103")) == (before[0] - 1, before[1] + 1)
    assert booking["flight_id"] == record["to_flight_id"] == flight(conn, "SC103")["flight_id"]
    assert record["transaction_status"] == "CONFIRMED" and record["external_confirmation"].startswith("SC-")
    assert booking["updated_at"] == record["resolved_at"]                       # one moment, one transaction
    for number in ("SC101", "SC103"):                                           # the count still equals the bookings
        assert seats(conn, number) == count(conn, "booking_reference b JOIN flight f USING (flight_id)",
                                            f"f.flight_number = '{number}' AND b.booking_status <> 'CANCELLED'")
    event = conn.execute("SELECT correlation_id FROM operational_event WHERE event_type = 'RebookingConfirmed'").fetchone()
    audited = conn.execute("SELECT correlation_id FROM audit_log WHERE action = 'REBOOKING_CONFIRMED'").fetchone()
    assert event["correlation_id"] == audited["correlation_id"] == record["idempotency_key"]


FAILING_WRITES = {
    "the second seat count": ("BEFORE UPDATE OF seats_sold ON ext_seat_inventory", "NEW.seats_sold < OLD.seats_sold"),
    "the rebooking record": ("BEFORE UPDATE OF transaction_status ON rebooking", "1"),
    "the booking": ("BEFORE UPDATE OF flight_id ON booking_reference", "1"),
    "the event": ("BEFORE INSERT ON operational_event", "NEW.event_type = 'RebookingConfirmed'"),
    "the audit record": ("BEFORE INSERT ON audit_log", "NEW.action = 'REBOOKING_CONFIRMED'"),
}


@pytest.mark.parametrize("failing", sorted(FAILING_WRITES))
def test_T05_a_failure_after_the_first_write_rolls_the_whole_rebooking_back(app, conn, failing):
    delay_sc101(app, conn)
    lucia = passenger(app, "lucia.ferrer")
    path = "/trips/" + trip(conn, "lucia.ferrer")["booking_id"]
    token = csrf(lucia, path)
    before, audit_before = business_state(conn), count(conn, "audit_log")
    fail_on(conn, "injected_failure", *FAILING_WRITES[failing])

    response = lucia.post(path + "/rebook", data={"csrf_token": token, "flight_id": flight(conn, "SC103")["flight_id"]})
    page = response.get_data(as_text=True)
    assert response.status_code == 500 and "Nothing was changed" in page
    assert "Rebooking confirmed" not in page and not any(word in page for word in INTERNALS)
    assert business_state(conn) == before                      # booking, both seat counts, rebooking record, events
    assert count(conn, "audit_log") == audit_before            # no record claims a rebooking that did not happen
    assert "Rebooking confirmed" not in lucia.get(path).get_data(as_text=True)

    conn.execute("DROP TRIGGER injected_failure")              # storage recovers: the same request now succeeds
    assert "Rebooking confirmed" in confirm_rebooking(lucia, path, flight(conn, "SC103")["flight_id"])
    assert (seats(conn, "SC101"), seats(conn, "SC103")) == (57, 42)


# ===================================== T06 authorization restriction (functional)

def test_T06_a_passenger_is_refused_everything_outside_their_own_bookings(app, conn):
    delay_sc101(app, conn)
    avery = passenger(app, "avery.collins")
    token = csrf(avery, "/trips")
    lucia_booking = trip(conn, "lucia.ferrer")
    alert = next(row for row in alerts(conn) if row["flight_id"] == seed.stable_id("flight", "SC402"))
    sc103 = flight(conn, "SC103")["flight_id"]
    before = business_state(conn)

    attempts = {
        "open the operations dashboard": (avery.get("/ops"), 403),
        "open the crew roster": (avery.get("/crew"), 403),
        "delay a flight": (avery.post(f"/ops/{sc103}/disruption", data={
            "csrf_token": token, "status": "CANCELLED", "reason": "Because"}), 403),
        "open a crew conflict": (avery.get(f"/crew/conflicts/{alert['alert_id']}"), 403),
        "confirm a crew replacement": (avery.post(f"/crew/conflicts/{alert['alert_id']}/replace", data={
            "csrf_token": token, "candidate_id": seed.stable_id("crew", "C2"),
            "assignment_version": "2", "flight_version": "1", "event_id": alert["event_id"] or ""}), 403),
        "open another passenger's booking": (avery.get(f"/trips/{lucia_booking['booking_id']}"), 404),
        "rebook another passenger's booking": (avery.post(f"/trips/{lucia_booking['booking_id']}/rebook", data={
            "csrf_token": token, "flight_id": sc103}), 404),
    }
    disclosed = ("Operations dashboard", "Crew roster", "Elena Marlowe", "Tomas Ibarra",
                 lucia_booking["external_booking_ref"], "Lucia")
    for what, (response, expected) in attempts.items():
        page = response.get_data(as_text=True)
        assert response.status_code == expected, what
        assert not any(text in page for text in disclosed), what

    assert business_state(conn) == before
    denied = conn.execute("SELECT actor_label, outcome FROM audit_log WHERE action = 'ACCESS_DENIED'").fetchall()
    assert [tuple(row) for row in denied] == [(PASSENGER[0], "DENIED")] * len(attempts)
    assert avery.get("/trips").status_code == 200              # still signed in, still sees their own trip


def test_T06_staff_roles_are_held_to_their_own_workspace_too(app, conn):
    delay_sc101(app, conn)
    alert = next(row for row in alerts(conn) if row["flight_id"] == seed.stable_id("flight", "SC402"))
    scheduler, dispatcher = staff(app, SCHEDULER), staff(app, DISPATCHER)
    before = business_state(conn)
    assert scheduler.post(f"/ops/{flight(conn, 'SC103')['flight_id']}/disruption", data={
        "csrf_token": csrf(scheduler, "/crew"), "status": "CANCELLED", "reason": "Because"}).status_code == 403
    assert dispatcher.post(f"/crew/conflicts/{alert['alert_id']}/replace", data={
        "csrf_token": csrf(dispatcher, "/ops"), "candidate_id": seed.stable_id("crew", "C2")}).status_code == 403
    assert business_state(conn) == before
    assert count(conn, "audit_log", "action = 'ACCESS_DENIED'") == 2


# ============================================ T07 failure condition (functional)

def test_T07_a_reservation_outage_leaves_the_booking_untouched_and_pending(app, conn):
    delay_sc101(app, conn)
    lucia = passenger(app, "lucia.ferrer")
    path = "/trips/" + trip(conn, "lucia.ferrer")["booking_id"]
    target = flight(conn, "SC103")["flight_id"]
    booking, sold = dict(trip(conn, "lucia.ferrer")), (seats(conn, "SC101"), seats(conn, "SC103"))

    app.config["RESERVATION_MODE"] = "unavailable"
    for _ in range(3):                                         # the passenger keeps pressing the button
        page = confirm_rebooking(lucia, path, target)
        assert "Rebooking pending" in page and "original booking is still on file" in page
        assert "Boarding pass" not in page and not any(word in page for word in INTERNALS)
    assert dict(trip(conn, "lucia.ferrer")) == booking
    assert (seats(conn, "SC101"), seats(conn, "SC103")) == sold
    pending = conn.execute("SELECT * FROM rebooking").fetchall()
    assert len(pending) == 1                                   # three presses, one request
    assert (pending[0]["transaction_status"], pending[0]["failure_reason"]) == ("PENDING", "RESERVATION_OUTCOME_UNRESOLVED")
    assert len(actions(conn, "REBOOKING_PENDING")) == 1 and actions(conn, "REBOOKING_CONFIRMED") == []

    app.config["RESERVATION_MODE"] = "available"               # the reservation system comes back
    assert "Rebooking confirmed" in confirm_rebooking(lucia, path, target)
    resolved = conn.execute("SELECT * FROM rebooking").fetchall()
    assert len(resolved) == 1 and resolved[0]["idempotency_key"] == pending[0]["idempotency_key"]
    assert (seats(conn, "SC101"), seats(conn, "SC103")) == (sold[0] - 1, sold[1] + 1)


# ====================================== T08 performance, NFR-PERF (non-functional)

def test_T08_all_58_passengers_are_notified_within_90_seconds_of_the_delay(app, conn, record_property):
    """Timed with a monotonic clock from the moment the dispatcher submits the
    delay until a delivered notification is on record for every affected
    passenger. Delivery is simulated: a record with a delivered status stands
    in for the push, SMS or e-mail provider's acknowledgement."""
    dispatcher = staff(app, DISPATCHER)
    path = f"/ops/{flight(conn, 'SC101')['flight_id']}/disruption"
    form = {"csrf_token": csrf(dispatcher, "/ops"), "status": "DELAYED", "minutes": "90", "reason": "Weather"}
    affected = count(conn, "booking_reference b JOIN flight f USING (flight_id)", "f.flight_number = 'SC101'")

    started = time.monotonic()
    response = dispatcher.post(path, data=form)
    notified = 0
    while time.monotonic() - started < 90:
        notified = conn.execute("SELECT COUNT(DISTINCT passenger_id) FROM notification"
                                " WHERE delivery_status = 'DELIVERED'").fetchone()[0]
        if notified >= affected:
            break
        time.sleep(0.01)
    elapsed = time.monotonic() - started

    record_property("delay_to_all_passengers_notified_seconds", round(elapsed, 3))
    print(f"\nT08 measured: {notified} of {affected} passengers notified in {elapsed:.3f} s (limit 90 s)")
    assert response.status_code == 303
    assert affected == notified == 58, f"{notified} of {affected} notified after {elapsed:.1f} s"
    assert elapsed < 90

    notices = conn.execute("""SELECT n.language, n.channel, n.created_at, n.disruption_at, p.language_preference
                              FROM notification n JOIN passenger p USING (passenger_id)
                              WHERE n.delivery_status = 'DELIVERED'""").fetchall()
    assert len(notices) == 58 and {row["channel"] for row in notices} == {"PUSH"}
    assert all(row["language"] == row["language_preference"] for row in notices)
    assert {row["language"] for row in notices} == {"en", "es", "pt", "ht"}
    slowest = max((db.from_ts(row["created_at"]) - db.from_ts(row["disruption_at"])).total_seconds() for row in notices)
    assert slowest < 90


# =========================== T09 security and reliability, NFR-SEC / NFR-REL (non-functional)

def test_T09_a_database_failure_during_a_delay_rolls_back_and_shows_no_internals(app, conn, caplog):
    dispatcher = staff(app, DISPATCHER)
    token = csrf(dispatcher, "/ops")
    before, audit_before = business_state(conn), count(conn, "audit_log")
    fail_on(conn, "injected_failure", "BEFORE INSERT ON notification", "(SELECT COUNT(*) FROM notification) >= 20")

    with caplog.at_level(logging.ERROR):
        response = dispatcher.post(f"/ops/{flight(conn, 'SC101')['flight_id']}/disruption", data={
            "csrf_token": token, "status": "DELAYED", "minutes": "90", "reason": "Weather"})
    page = response.get_data(as_text=True)
    assert response.status_code == 500 and "Something went wrong" in page and "Nothing was changed" in page
    assert "Notified" not in page and not any(word in page for word in INTERNALS)
    assert response.headers["Cache-Control"] == "no-store" and "Content-Security-Policy" in response.headers

    assert business_state(conn) == before                       # flight, 58 bookings, 20 notices, crew duties: all undone
    assert flight(conn, "SC101")["flight_status"] == "ON_TIME" and count(conn, "notification") == 0
    assert count(conn, "audit_log") == audit_before             # nothing claims the delay happened
    assert "injected storage failure" in caplog.text            # the detail went to the server log instead
    assert "SC101 delayed" not in dispatcher.get("/ops").get_data(as_text=True)


@pytest.mark.parametrize("down, delivered, failed_records, summary", [
    ({"PUSH"}, 58, 58, "Notified 58 of 58 passengers."),                    # falls back to SMS
    ({"PUSH", "SMS"}, 58, 116, "Notified 58 of 58 passengers."),            # falls back to e-mail
    ({"PUSH", "SMS", "EMAIL"}, 0, 174, "Notified 0 of 58 passengers."),     # nothing gets through
])
def test_T09_a_notification_failure_keeps_the_delay_and_reports_delivery_accurately(app, conn, down, delivered,
                                                                                   failed_records, summary):
    app.config["NOTIFICATION_FAILED_CHANNELS"] = down
    dispatcher = delay_sc101(app, conn)
    page = dispatcher.get("/ops").get_data(as_text=True)
    assert summary in page
    assert ("Delivery failed for 58 passengers." in page) == (delivered == 0)
    assert flight(conn, "SC101")["flight_status"] == "DELAYED"              # the operational change stands
    assert count(conn, "notification", "delivery_status = 'DELIVERED'") == delivered
    assert count(conn, "notification", "delivery_status = 'FAILED'") == failed_records
    assert count(conn, "operational_event", "event_type = 'NotificationFailed'") == (1 if delivered == 0 else 0)
    assert actions(conn, "FLIGHT_CHANGED")[0]["failed_passengers"] == 58 - delivered
    lucia = passenger(app, "lucia.ferrer")
    assert ("El vuelo SC101" in lucia.get("/trips").get_data(as_text=True)) == (delivered == 58)
    assert "Self-service rebooking" in lucia.get("/trips/" + trip(conn, "lucia.ferrer")["booking_id"]).get_data(as_text=True)


def test_T09_if_the_audit_trail_cannot_be_written_the_action_does_not_happen(app, conn):
    """The documented limit of the design: the audit record is written in the
    same transaction as the change, so without audit storage there is no
    change, and the user is told nothing was done."""
    dispatcher = staff(app, DISPATCHER)
    token = csrf(dispatcher, "/ops")
    before = business_state(conn)
    fail_on(conn, "injected_failure", "BEFORE INSERT ON audit_log")
    response = dispatcher.post(f"/ops/{flight(conn, 'SC101')['flight_id']}/disruption", data={
        "csrf_token": token, "status": "DELAYED", "minutes": "90", "reason": "Weather"})
    page = response.get_data(as_text=True)
    assert response.status_code == 500 and "Nothing was changed" in page and not any(word in page for word in INTERNALS)
    assert business_state(conn) == before and count(conn, "notification") == 0
    assert app.test_client().get("/").status_code == 200        # the public board still answers


def test_T09_no_page_in_the_whole_workflow_shows_a_secret_or_an_internal(app, conn):
    pages = []
    dispatcher = delay_sc101(app, conn)
    scheduler, lucia = staff(app, SCHEDULER), passenger(app, "lucia.ferrer")
    alert = next(row for row in alerts(conn) if row["flight_id"] == seed.stable_id("flight", "SC402"))
    path = "/trips/" + trip(conn, "lucia.ferrer")["booking_id"]
    pages += [dispatcher.get("/ops"), scheduler.get("/crew"), scheduler.get(f"/crew/conflicts/{alert['alert_id']}"),
              lucia.get("/trips"), lucia.get(path), lucia.get("/ops"), lucia.get("/no-such-page"),
              lucia.post(path + "/rebook", data={"flight_id": "x"}), app.test_client().get("/"),
              app.test_client().get("/login")]
    pages.append(lucia.post(path + "/rebook", data={"csrf_token": csrf(lucia, path),
                                                    "flight_id": flight(conn, "SC103")["flight_id"]}, follow_redirects=True))
    with lucia.session_transaction() as session:
        secrets = [session["sid"], auth._hash_session_key(session["sid"])]
    secrets += [row[0] for row in conn.execute("SELECT password_hash FROM app_user")]
    secrets += [seed.DEMO_PASSENGER_PASSWORD] + [account[2] for account in seed.DEMO_STAFF]
    assert len(pages) == 11
    for response in pages:
        page = response.get_data(as_text=True)
        assert not any(secret in page for secret in secrets), response.request.path
        assert not any(word in page for word in INTERNALS), response.request.path
