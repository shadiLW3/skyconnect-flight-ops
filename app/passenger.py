"""Passenger portal: a signed-in passenger's own trips (FR-PAX-01).

Every query here is filtered by the signed-in passenger's id, so one
passenger can never read another passenger's booking.
"""
from __future__ import annotations

import uuid

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import audit, rebooking, reservation
from .auth import role_required
from .db import get_db, transaction
from .validation import record_id

bp = Blueprint("passenger", __name__, url_prefix="/trips")

_BOOKING_COLUMNS = """
    b.booking_id, b.passenger_id, b.flight_id, b.version, p.consent_rebooking, b.external_booking_ref, b.booking_status, b.boarding_pass_code,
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
        JOIN passenger AS p ON p.passenger_id = b.passenger_id
        WHERE b.passenger_id = ? AND b.booking_status <> 'CANCELLED'
        ORDER BY f.scheduled_departure
        """,
        (g.user["passenger_id"],),
    ).fetchall()
    notices = get_db().execute(
        """SELECT n.message, n.language, n.channel, n.created_at FROM notification n
           WHERE n.passenger_id = ? AND n.delivery_status = 'DELIVERED'
           ORDER BY n.created_at DESC, n.rowid DESC""", (g.user["passenger_id"],),
    ).fetchall()
    return render_template("passenger/trips.html", bookings=bookings, notices=notices)


def _owned_booking(booking_id):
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
        JOIN passenger AS p ON p.passenger_id = b.passenger_id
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
    return row


@bp.get("/<booking_id>")
@role_required("PASSENGER")
def booking(booking_id):
    row = _owned_booking(booking_id)
    conn = get_db()
    attempt = rebooking.latest(conn, row["booking_id"])
    eligible = row["booking_status"] == "DISRUPTED" and row["consent_rebooking"]
    options = reservation.alternatives(conn, row) if eligible else []
    return render_template("passenger/booking.html", booking=row, attempt=attempt,
                           eligible=eligible, options=options)


@bp.post("/<booking_id>/rebook")
@role_required("PASSENGER")
def rebook(booking_id):
    # Check ownership before taking the lock so a denied request can be audited
    # independently. Refresh the row under the lock before checking inventory.
    row = _owned_booking(booking_id)
    conn = get_db()
    # The chosen flight arrives in a form field, so it can be altered. It is
    # read as an id here and checked against this booking's real options
    # inside the transaction.
    choices = request.form.getlist("flight_id")
    destination = record_id(choices[0]) if len(choices) == 1 else None
    with transaction(conn):
        row = _owned_booking(row["booking_id"])
        state = rebooking.confirm(conn, row, destination, g.user)
    messages = {
        "INVALID_CHOICE": ("Choose one of the listed flights.", "error"),
        "CONFIRMED": ("Rebooking confirmed. Your new boarding pass is below.", "success"),
        "PENDING": ("Rebooking pending. Your original booking is still on file while we confirm the outcome.", "info"),
        "FAILED": ("That seat or flight is no longer available. Choose from the updated options.", "error"),
        "INELIGIBLE": ("This booking is not eligible for another rebooking.", "error"),
    }
    flash(*messages[state])
    return redirect(url_for("passenger.booking", booking_id=row["booking_id"]), code=303)
