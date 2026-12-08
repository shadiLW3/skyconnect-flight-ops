"""Passenger portal: a signed-in passenger's own trips (FR-PAX-01).

Every query here is filtered by the signed-in passenger's id, so one
passenger can never read another passenger's booking.
"""
from __future__ import annotations

import uuid

from flask import Blueprint, abort, g, render_template

from . import audit
from .auth import role_required
from .db import get_db

bp = Blueprint("passenger", __name__, url_prefix="/trips")

_BOOKING_COLUMNS = """
    b.booking_id, b.external_booking_ref, b.booking_status, b.boarding_pass_code,
    f.flight_number, f.origin, f.destination, f.scheduled_departure, f.scheduled_arrival,
    f.estimated_departure, f.estimated_arrival, f.gate, f.flight_status, f.delay_reason
"""


@bp.get("")
@role_required("PASSENGER")
def trips():
    bookings = get_db().execute(
        f"""
        SELECT {_BOOKING_COLUMNS}
        FROM booking_reference AS b
        JOIN flight AS f ON f.flight_id = b.flight_id
        WHERE b.passenger_id = ? AND b.booking_status <> 'CANCELLED'
        ORDER BY f.scheduled_departure
        """,
        (g.user["passenger_id"],),
    ).fetchall()
    return render_template("passenger/trips.html", bookings=bookings)


@bp.get("/<booking_id>")
@role_required("PASSENGER")
def booking(booking_id: str):
    try:
        booking_id = str(uuid.UUID(booking_id))
    except ValueError:
        abort(404)

    conn = get_db()
    row = conn.execute(
        f"""
        SELECT {_BOOKING_COLUMNS}
        FROM booking_reference AS b
        JOIN flight AS f ON f.flight_id = b.flight_id
        WHERE b.booking_id = ? AND b.passenger_id = ?
        """,
        (booking_id, g.user["passenger_id"]),
    ).fetchone()
    if row is None:
        # Someone else's booking and a booking that does not exist look the
        # same to the caller (404), but a real booking id is worth recording.
        exists = conn.execute(
            "SELECT 1 FROM booking_reference WHERE booking_id = ?", (booking_id,)
        ).fetchone()
        if exists is not None:
            audit.record(conn, "ACCESS_DENIED", "booking_reference", "DENIED", actor=g.user,
                         entity_id=booking_id, detail={"reason": "not_the_owner"})
        abort(404)
    return render_template("passenger/booking.html", booking=row)
