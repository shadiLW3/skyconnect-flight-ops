"""Crew scheduling: the roster with each assignment's compliance status."""
from __future__ import annotations

from flask import Blueprint, render_template

from .auth import role_required
from .db import get_db

bp = Blueprint("crew", __name__, url_prefix="/crew")


@bp.get("")
@role_required("CREW_SCHEDULER")
def roster():
    assignments = get_db().execute(
        """
        SELECT a.assignment_id, a.assigned_role, a.duty_start, a.duty_end,
               a.compliance_status, a.ruleset_version,
               c.full_name, c.qualification, c.base_station,
               f.flight_number, f.origin, f.destination, f.estimated_departure, f.flight_status
        FROM crew_assignment AS a
        JOIN crew_member AS c ON c.crew_id = a.crew_id
        JOIN flight AS f ON f.flight_id = a.flight_id
        WHERE a.assignment_status = 'ACTIVE'
        ORDER BY f.estimated_departure, f.flight_number,
                 CASE a.assigned_role WHEN 'CAPTAIN' THEN 0 ELSE 1 END
        """
    ).fetchall()
    reserves = get_db().execute(
        """
        SELECT c.full_name, c.crew_role, c.qualification, c.base_station, c.availability
        FROM crew_member AS c
        WHERE NOT EXISTS (SELECT 1 FROM crew_assignment AS a
                           WHERE a.crew_id = c.crew_id AND a.assignment_status = 'ACTIVE')
        ORDER BY c.crew_role, c.full_name
        """
    ).fetchall()
    return render_template("crew/roster.html", assignments=assignments, reserves=reserves)
