"""Dispatch: one view of every flight with its aircraft, crew and gate (FR-SCH-01)."""
from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import audit
from .auth import role_required
from .db import from_ts, get_db, now_ts, transaction
from .disruption import change_flight, reconcile_recorded_delay
from .validation import is_one_line_of_text, record_id, whole_number

bp = Blueprint("dispatch", __name__, url_prefix="/ops")


@bp.get("")
@role_required("DISPATCHER")
def dashboard():
    conn = get_db()
    flights = conn.execute(
        """
        SELECT f.flight_id, f.flight_number, f.origin, f.destination, f.aircraft_type,
               f.scheduled_departure, f.estimated_departure, f.gate, f.flight_status,
               f.delay_reason, f.updated_at,
               (SELECT COUNT(*) FROM booking_reference AS b
                 WHERE b.flight_id = f.flight_id AND b.booking_status <> 'CANCELLED') AS booked,
               i.seats_total,
               cap.full_name AS captain, cap_a.compliance_status AS captain_status,
               fo.full_name AS first_officer, fo_a.compliance_status AS first_officer_status
        FROM flight AS f
        JOIN ext_seat_inventory AS i ON i.flight_id = f.flight_id
        LEFT JOIN crew_assignment AS cap_a
               ON cap_a.flight_id = f.flight_id AND cap_a.assignment_status = 'ACTIVE'
              AND cap_a.assigned_role = 'CAPTAIN'
        LEFT JOIN crew_member AS cap ON cap.crew_id = cap_a.crew_id
        LEFT JOIN crew_assignment AS fo_a
               ON fo_a.flight_id = f.flight_id AND fo_a.assignment_status = 'ACTIVE'
              AND fo_a.assigned_role = 'FIRST_OFFICER'
        LEFT JOIN crew_member AS fo ON fo.crew_id = fo_a.crew_id
        ORDER BY f.scheduled_departure, f.flight_number
        """
    ).fetchall()
    crew_gaps = conn.execute(
        """SELECT x.message FROM ops_alert AS x
           JOIN crew_assignment AS a ON a.assignment_id = x.assignment_id AND a.flight_id = x.flight_id
           JOIN flight AS f ON f.flight_id = a.flight_id
           WHERE x.alert_type = 'CREW_GAP' AND x.target_role = 'DISPATCHER' AND x.alert_status = 'OPEN'
             AND a.assignment_status = 'ACTIVE' AND f.flight_status IN ('ON_TIME', 'DELAYED')
           ORDER BY x.created_at, x.alert_id""",
    ).fetchall()
    return render_template("dispatch/dashboard.html", flights=flights, crew_gaps=crew_gaps)


REASON_LIMIT = 160
MAX_DELAY_MINUTES = 1440


def _read_disruption_form(form):
    """Check every field of the delay / cancel form.

    Returns (status, minutes, reason, problems). Each problem is a short code
    for the audit trail and the message shown to the dispatcher.
    """
    problems = []
    status = form.get("status", "")
    if status not in ("DELAYED", "CANCELLED"):
        problems.append(("action_not_recognised", "Choose Delay or Cancel flight."))

    reason = form.get("reason", "").strip()
    if not reason:
        problems.append(("reason_missing", "Enter a reason for the change."))
    elif len(reason) > REASON_LIMIT:
        problems.append(("reason_too_long", f"Keep the reason to {REASON_LIMIT} characters or fewer."))
    elif not is_one_line_of_text(reason):
        problems.append(("reason_not_plain_text", "Write the reason as plain text on one line."))

    minutes = 0
    if status == "DELAYED":
        typed = form.get("minutes", "").strip()
        number = whole_number(typed)
        if not typed:
            problems.append(("minutes_missing", f"Enter the delay in minutes, from 1–{MAX_DELAY_MINUTES}."))
        elif number is None:
            problems.append(("minutes_not_a_whole_number",
                             f"Enter the delay as a whole number of minutes from 1–{MAX_DELAY_MINUTES}, like 45."))
        elif not 1 <= number <= MAX_DELAY_MINUTES:
            problems.append(("minutes_out_of_range",
                             f"Enter a delay of 1–{MAX_DELAY_MINUTES} minutes after scheduled departure."))
        else:
            minutes = number
    return status, minutes, reason, problems


def _record_refusal(conn, flight_id, reasons):
    """Who was refused, on which flight and why. Never what they typed."""
    audit.record(conn, "FLIGHT_CHANGE_REFUSED", "flight", "DENIED", actor=g.user, entity_id=flight_id,
                 detail={"form": "flight_disruption", "reasons": reasons})


@bp.post("/<flight_id>/disruption")
@role_required("DISPATCHER")
def disrupt(flight_id):
    conn = get_db()
    # The flight id comes from the address the form was posted to, so it can
    # be altered. It must be a real flight before anything else is read.
    known_id = record_id(flight_id)
    if known_id is None or conn.execute(
            "SELECT 1 FROM flight WHERE flight_id = ?", (known_id,)).fetchone() is None:
        _record_refusal(conn, known_id, ["flight_id_malformed" if known_id is None else "flight_not_found"])
        abort(404)

    status, minutes, reason, problems = _read_disruption_form(request.form)
    if problems:
        _record_refusal(conn, known_id, [code for code, _ in problems])
        for _, message in problems:
            flash(message, "error")
        return redirect(url_for("dispatch.dashboard"), code=303)

    with transaction(conn):
        flight = conn.execute("SELECT * FROM flight WHERE flight_id = ?", (known_id,)).fetchone()
        if flight is None:
            abort(404)
        if (flight["flight_status"] in {"CANCELLED", "DEPARTED"}
                or flight["estimated_departure"] <= now_ts()):
            # A stale page: the flight was cancelled or left after it was loaded.
            _record_refusal(conn, known_id, ["flight_no_longer_active"])
            flash("Only upcoming, active flights can be disrupted.", "error")
        elif (status == flight["flight_status"] and reason == flight["delay_reason"]
              and (from_ts(flight["estimated_departure"]) -
                   from_ts(flight["scheduled_departure"])).total_seconds() == minutes * 60):
            reconcile_recorded_delay(conn, flight, g.user)
            flash("That delay has already been recorded.", "info")
        else:
            count, failed = change_flight(conn, flight, status, minutes, reason, g.user)
            flash(f"{flight['flight_number']} {status.lower()}. "
                  f"Notified {count - failed} of {count} passengers.", "success")
            if failed:
                flash(f"Delivery failed for {failed} passengers.", "error")
    return redirect(url_for("dispatch.dashboard"), code=303)
