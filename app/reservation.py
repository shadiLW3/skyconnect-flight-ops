"""Local reservation adapter. All changes share the caller's SQLite transaction."""
from flask import current_app

from .db import new_id, now_ts


def alternatives(conn, booking):
    return conn.execute(
        """SELECT f.flight_id, f.flight_number, f.estimated_departure,
                  i.seats_total - i.seats_sold AS seats_available
           FROM flight f JOIN ext_seat_inventory i USING (flight_id)
           WHERE f.origin = ? AND f.destination = ? AND f.flight_id <> ?
             AND f.flight_status IN ('ON_TIME', 'DELAYED') AND f.estimated_departure > ?
             AND i.seats_sold < i.seats_total
             AND NOT EXISTS (SELECT 1 FROM booking_reference b
                 WHERE b.passenger_id = ? AND b.flight_id = f.flight_id AND b.booking_status <> 'CANCELLED')
           ORDER BY f.estimated_departure, f.flight_number""",
        (booking["origin"], booking["destination"], booking["flight_id"], now_ts(),
         booking["passenger_id"]),
    ).fetchall()


def transfer(conn, booking, attempt):
    """Return a definitive confirmation, a definitive refusal, or an unresolved outcome.

    The persisted attempt supplies its stable idempotency key. The local mock's
    response and inventory writes commit in the same transaction as the booking.
    """
    if current_app.config["RESERVATION_MODE"] in {"unavailable", "unknown"}:
        return "PENDING", None
    if not any(f["flight_id"] == attempt["to_flight_id"] for f in alternatives(conn, booking)):
        return "FAILED", None
    conn.execute("UPDATE ext_seat_inventory SET seats_sold = seats_sold + 1 WHERE flight_id = ?",
                 (attempt["to_flight_id"],))
    conn.execute("UPDATE ext_seat_inventory SET seats_sold = seats_sold - 1 WHERE flight_id = ?",
                 (booking["flight_id"],))
    return "CONFIRMED", "SC-" + new_id().upper()
