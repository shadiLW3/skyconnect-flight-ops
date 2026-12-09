"""Dispatch: one view of every flight with its aircraft, crew and gate (FR-SCH-01)."""
from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import role_required
from .db import from_ts, get_db, now_ts, transaction
from .disruption import change_flight, reconcile_recorded_delay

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


@bp.post("/<flight_id>/disruption")
@role_required("DISPATCHER")
def disrupt(flight_id):
    status = request.form.get("status")
    reason = request.form.get("reason", "").strip()
    try:
        minutes = int(request.form.get("minutes", "")) if status == "DELAYED" else 0
    except ValueError:
        minutes = 0
    if (status not in {"DELAYED", "CANCELLED"} or not 1 <= len(reason) <= 160
            or (status == "DELAYED" and not 1 <= minutes <= 1440)):
        flash("Enter a reason and, for a delay, 1–1440 minutes after scheduled departure.", "error")
        return redirect(url_for("dispatch.dashboard"), code=303)

    conn = get_db()
    with transaction(conn):
        flight = conn.execute("SELECT * FROM flight WHERE flight_id = ?", (flight_id,)).fetchone()
        if flight is None:
            abort(404)
        if (flight["flight_status"] in {"CANCELLED", "DEPARTED"}
                or flight["estimated_departure"] <= now_ts()):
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
