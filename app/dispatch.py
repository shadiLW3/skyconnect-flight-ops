"""Dispatch: one view of every flight with its aircraft, crew and gate (FR-SCH-01)."""
from __future__ import annotations

from flask import Blueprint, render_template

from .auth import role_required
from .db import get_db

bp = Blueprint("dispatch", __name__, url_prefix="/ops")


@bp.get("")
@role_required("DISPATCHER")
def dashboard():
    flights = get_db().execute(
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
    return render_template("dispatch/dashboard.html", flights=flights)
