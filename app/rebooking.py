"""Passenger rebooking orchestration under the caller's write lock."""
from . import audit, reservation
from .db import new_id, now_ts
from .events import record_event


def latest(conn, booking_id):
    return conn.execute(
        """SELECT r.*, f.flight_number FROM rebooking r JOIN flight f ON f.flight_id = r.to_flight_id
           WHERE booking_id = ? ORDER BY r.rowid DESC LIMIT 1""", (booking_id,),
    ).fetchone()


def _refuse(conn, booking_id, actor, reason):
    """Record a refused request: who, which booking and why, not what was sent."""
    audit.record(conn, "REBOOKING_REFUSED", "booking_reference", "DENIED", actor, booking_id,
                 {"reason": reason})


def confirm(conn, booking, destination, actor):
    """Rebook ``booking`` onto ``destination`` inside the caller's transaction.

    ``destination`` is the submitted flight id, or None if what was submitted
    was not an id at all. Eligibility, consent and the choice itself are all
    checked here, under the write lock, whatever the page offered.
    """
    booking_id = booking["booking_id"]
    attempt = latest(conn, booking_id)
    if booking["booking_status"] != "DISRUPTED" or not booking["consent_rebooking"]:
        _refuse(conn, booking_id, actor,
                "no_rebooking_consent" if not booking["consent_rebooking"] else "booking_not_disrupted")
        return "INELIGIBLE"
    if destination is None:
        _refuse(conn, booking_id, actor, "flight_choice_missing_or_malformed")
        return "INVALID_CHOICE"
    if attempt and attempt["transaction_status"] == "PENDING":
        if destination != attempt["to_flight_id"]:
            return "PENDING"
    else:
        exists = conn.execute(
            "SELECT 1 FROM flight WHERE flight_id = ? AND origin = ? AND destination = ?",
            (destination, booking["origin"], booking["destination"]),
        ).fetchone()
        if not exists or destination == booking["flight_id"]:
            _refuse(conn, booking_id, actor, "flight_not_on_this_route")
            return "FAILED"
        conn.execute(
            """INSERT INTO rebooking (rebooking_id, booking_id, from_flight_id, to_flight_id,
                   idempotency_key, requested_by, requested_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (new_id(), booking_id, booking["flight_id"], destination, new_id(),
             actor["user_id"], now_ts()),
        )
        attempt = latest(conn, booking_id)

    state, reference = reservation.transfer(conn, booking, attempt)
    correlation = attempt["idempotency_key"]
    if state == "PENDING":
        if not attempt["failure_reason"]:
            conn.execute(
                "UPDATE rebooking SET failure_reason = ? WHERE rebooking_id = ?",
                ("RESERVATION_OUTCOME_UNRESOLVED", attempt["rebooking_id"]),
            )
            audit.record(conn, "REBOOKING_PENDING", "rebooking", "FAILED", actor,
                         attempt["rebooking_id"], {"booking_id": booking_id}, correlation)
        return state

    at = now_ts()
    reason = "SEAT_OR_FLIGHT_UNAVAILABLE" if state == "FAILED" else None
    conn.execute(
        """UPDATE rebooking SET transaction_status = ?, external_confirmation = ?,
           failure_reason = ?, resolved_at = ? WHERE rebooking_id = ?""",
        (state, reference, reason, at, attempt["rebooking_id"]),
    )
    if state == "CONFIRMED":
        conn.execute(
            """UPDATE booking_reference SET flight_id = ?, booking_status = 'CONFIRMED',
               boarding_pass_code = ?, updated_at = ?, version = version + 1 WHERE booking_id = ?""",
            (destination, "BP-" + new_id().upper(), at, booking_id),
        )
        record_event(conn, "RebookingConfirmed", "passenger", "booking_reference", booking_id,
                     booking["version"] + 1, {"to_flight_id": destination}, correlation)
    audit.record(conn, "REBOOKING_" + state, "rebooking",
                 "SUCCESS" if state == "CONFIRMED" else "FAILED", actor, attempt["rebooking_id"],
                 {"booking_id": booking_id, "to_flight_id": destination, "reason": reason}, correlation)
    return state
