"""Stage 3 acceptance and transaction checks against the demo scenario."""
from app import db
from test_auth import DISPATCHER, csrf, sign_in
from app.seed import DEMO_PASSENGER_PASSWORD


def flight(conn, number):
    return conn.execute("SELECT * FROM flight WHERE flight_number = ?", (number,)).fetchone()


def trip(conn, email):
    return conn.execute(
        """SELECT b.* FROM booking_reference b JOIN passenger p USING (passenger_id)
           WHERE p.email = ?""", (email + "@example.com",),
    ).fetchone()


def passenger(app, name):
    client = app.test_client()
    assert sign_in(client, name + "@example.com", DEMO_PASSENGER_PASSWORD).status_code == 302
    return client


def disrupt(app, conn, status="DELAYED", minutes="90", reason="Weather"):
    client = app.test_client()
    assert sign_in(client, *DISPATCHER).status_code == 302
    response = client.post(
        f"/ops/{flight(conn, 'SC101')['flight_id']}/disruption",
        data={"csrf_token": csrf(client, "/ops"), "status": status, "minutes": minutes, "reason": reason},
        follow_redirects=True,
    )
    assert response.status_code == 200
    return client, response.get_data(as_text=True)


def confirm(client, path, flight_id, token=None):
    response = client.post(path + "/rebook", data={
        "flight_id": flight_id, "csrf_token": token or csrf(client, path),
    }, follow_redirects=True)
    return response.get_data(as_text=True)


def test_delay_notice_and_confirm(app, conn):
    dispatch, dashboard = disrupt(app, conn)
    original = flight(conn, "SC101")
    assert original["flight_status"] == "DELAYED"
    assert (db.from_ts(original["estimated_departure"]) -
            db.from_ts(original["scheduled_departure"])).total_seconds() == 5400
    display_time = app.jinja_env.filters["flight_time"](original["estimated_departure"])
    assert "Delayed" in dashboard and display_time in dashboard
    assert display_time in dispatch.get("/").get_data(as_text=True)
    assert "Delayed" in dispatch.get("/").get_data(as_text=True)

    lucia = passenger(app, "lucia.ferrer")
    booking = trip(conn, "lucia.ferrer")
    notice = conn.execute("SELECT * FROM notification WHERE passenger_id = ?",
                          (booking["passenger_id"],)).fetchone()
    deliveries = conn.execute("SELECT * FROM notification WHERE delivery_status = 'DELIVERED'").fetchall()
    assert len(deliveries) == 58
    elapsed = [(db.from_ts(n["created_at"]) - db.from_ts(n["disruption_at"])).total_seconds()
               for n in deliveries]
    assert all(0 <= seconds < 90 for seconds in elapsed)
    print(f"All {len(deliveries)} simulated deliveries recorded. Max stored lag: {max(elapsed):.0f}s.")
    text = lucia.get("/trips").get_data(as_text=True)
    assert notice["language"] == "es" and "Condiciones meteorológicas" in text
    assert "El vuelo SC101 está retrasado" in text

    path = "/trips/" + booking["booking_id"]
    choices = lucia.get(path).get_data(as_text=True)
    assert "SC103" in choices and "35 seats available" in choices
    assert "SC105" in choices and "1 seat available" in choices and "SC107" not in choices
    assert "Rebooking confirmed" in confirm(lucia, path, flight(conn, "SC103")["flight_id"])
    saved = trip(conn, "lucia.ferrer")
    assert saved["boarding_pass_code"] in lucia.get(path).get_data(as_text=True)
    assert saved["flight_id"] == flight(conn, "SC103")["flight_id"]
    assert "SC103" in lucia.get("/trips").get_data(as_text=True)
    loads = dispatch.get("/ops").get_data(as_text=True)
    assert "57 / 76" in loads and "42 / 76" in loads
    inventory = conn.execute(
        """SELECT f.flight_number, i.seats_sold FROM ext_seat_inventory i JOIN flight f USING (flight_id)
           WHERE f.flight_number IN ('SC101','SC103')"""
    )
    assert dict(inventory) == {"SC101": 57, "SC103": 42}


def test_stale_last_seat_and_unaffected_passenger(app, conn):
    disrupt(app, conn)
    target = flight(conn, "SC105")["flight_id"]
    avery = passenger(app, "avery.collins")
    rafael = passenger(app, "rafael.moura")
    avery_path = "/trips/" + trip(conn, "avery.collins")["booking_id"]
    rafael_booking = trip(conn, "rafael.moura")
    rafael_path = "/trips/" + rafael_booking["booking_id"]
    assert "1 seat available" in rafael.get(rafael_path).get_data(as_text=True)
    token = csrf(rafael, rafael_path)
    assert "Rebooking confirmed" in confirm(avery, avery_path, target)
    result = confirm(rafael, rafael_path, target, token)
    assert "no longer available" in result and "SC103" in result and "SC105" not in result
    assert dict(trip(conn, "rafael.moura")) == dict(rafael_booking)
    jordan = passenger(app, "jordan.blake")
    assert "Disruption notifications" not in jordan.get("/trips").get_data(as_text=True)
    url = "/trips/" + trip(conn, "jordan.blake")["booking_id"]
    assert "Self-service rebooking" not in jordan.get(url).get_data(as_text=True)


def test_pending_retry_is_idempotent(app, conn):
    disrupt(app, conn)
    lucia = passenger(app, "lucia.ferrer")
    booking = trip(conn, "lucia.ferrer")
    path = "/trips/" + booking["booking_id"]
    target = flight(conn, "SC103")["flight_id"]
    for mode in ("unavailable", "unknown"):
        app.config["RESERVATION_MODE"] = mode
        result = confirm(lucia, path, target)
        assert "Rebooking pending" in result and "Boarding pass" not in result
        assert dict(trip(conn, "lucia.ferrer")) == dict(booking)
    assert "Rebooking pending" in confirm(lucia, path, flight(conn, "SC105")["flight_id"])
    before = conn.execute("SELECT * FROM rebooking").fetchall()
    assert len(before) == 1 and before[0]["transaction_status"] == "PENDING"
    app.config["RESERVATION_MODE"] = "available"
    assert "Rebooking confirmed" in confirm(lucia, path, target)
    confirm(lucia, path, target)
    after = conn.execute("SELECT * FROM rebooking").fetchall()
    assert len(after) == 1 and after[0]["idempotency_key"] == before[0]["idempotency_key"]
    assert after[0]["transaction_status"] == "CONFIRMED" and after[0]["external_confirmation"]


def test_cancellation_with_fallback_and_total_failure(app, conn):
    app.config["NOTIFICATION_FAILED_CHANNELS"] = {"PUSH"}
    _, result = disrupt(app, conn, status="CANCELLED", minutes="")
    assert "Notified 58 of 58" in result
    assert "Cancelled" in result
    assert conn.execute("SELECT COUNT(*) FROM notification WHERE channel = 'PUSH' AND delivery_status = 'FAILED'").fetchone()[0] == 58
    assert conn.execute("SELECT COUNT(*) FROM notification WHERE channel IN ('SMS', 'EMAIL') AND delivery_status = 'DELIVERED'").fetchone()[0] == 58

    app.config["NOTIFICATION_FAILED_CHANNELS"] = {"PUSH", "SMS", "EMAIL"}
    client = app.test_client()
    sign_in(client, *DISPATCHER)
    path = f"/ops/{flight(conn, 'SC210')['flight_id']}/disruption"
    client.post(path, data={"csrf_token": csrf(client, "/ops"), "status": "CANCELLED", "reason": "Weather"})
    jordan = passenger(app, "jordan.blake")
    assert "Disruption notifications" not in jordan.get("/trips").get_data(as_text=True)
    assert conn.execute("SELECT COUNT(*) FROM operational_event WHERE event_type = 'NotificationFailed'").fetchone()[0] == 1


def test_invalid_delay_and_cross_account_rebooking(app, conn):
    dispatch, result = disrupt(app, conn, minutes="-10")
    assert "1–1440" in result and flight(conn, "SC101")["flight_status"] == "ON_TIME"
    assert conn.execute("SELECT COUNT(*) FROM notification").fetchone()[0] == 0
    lucia = passenger(app, "lucia.ferrer")
    other = trip(conn, "avery.collins")
    response = lucia.post("/trips/" + other["booking_id"] + "/rebook", data={
        "csrf_token": csrf(lucia, "/trips"), "flight_id": flight(conn, "SC103")["flight_id"],
    })
    assert response.status_code == 404


def test_failed_booking_write_rolls_back_both_seat_counts(app, conn):
    disrupt(app, conn)
    lucia = passenger(app, "lucia.ferrer")
    booking = trip(conn, "lucia.ferrer")
    path = "/trips/" + booking["booking_id"]
    target = flight(conn, "SC103")["flight_id"]
    original_inventory = conn.execute("SELECT flight_id, seats_sold FROM ext_seat_inventory").fetchall()
    conn.execute(
        """CREATE TRIGGER test_fail_booking_transfer BEFORE UPDATE OF flight_id ON booking_reference
           BEGIN SELECT RAISE(ABORT, 'simulated database failure'); END"""
    )
    assert "Nothing was changed" in confirm(lucia, path, target)
    assert dict(trip(conn, "lucia.ferrer")) == dict(booking)
    assert conn.execute("SELECT COUNT(*) FROM rebooking").fetchone()[0] == 0
    assert conn.execute("SELECT flight_id, seats_sold FROM ext_seat_inventory").fetchall() == original_inventory
