"""Crew scheduling: the roster with each assignment's compliance status."""
from __future__ import annotations

import json

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import crew_rest
from .auth import role_required
from .crew_eligibility import duration_text, evaluate_candidates
from .db import get_db, now_ts, transaction
from .validation import record_id

bp = Blueprint("crew", __name__, url_prefix="/crew")


def _conflict_summary(target, at):
    evidence = json.loads(target["conflict_evidence"] or "{}")
    actual = evidence.get("rest_seconds")
    required = evidence.get("required_rest_seconds")
    rest = None
    if actual is not None and required is not None:
        rest = f"Report {duration_text(-actual)} before release" if actual < 0 else duration_text(actual)
        required = duration_text(required)
    return dict(target, actual_rest=rest, required_rest=required, actionable=crew_rest.actionable(target, at),
                rest_seconds=actual, required_seconds=evidence.get("required_rest_seconds"))


@bp.get("")
@role_required("CREW_SCHEDULER")
def roster():
    conn = get_db()
    at = now_ts()
    conflicts = [_conflict_summary(target, at) for target in crew_rest.open_conflicts(conn)]
    assignments = conn.execute(
        """
        SELECT a.assignment_id, a.assigned_role, a.duty_start, a.duty_end,
               a.compliance_status, a.ruleset_version,
               c.full_name, c.qualification, c.base_station,
               f.flight_number, f.origin, f.destination
        FROM crew_assignment AS a
        JOIN crew_member AS c ON c.crew_id = a.crew_id
        JOIN flight AS f ON f.flight_id = a.flight_id
        WHERE a.assignment_status = 'ACTIVE'
        ORDER BY f.estimated_departure, f.flight_number,
                 CASE a.assigned_role WHEN 'CAPTAIN' THEN 0 ELSE 1 END
        """
    ).fetchall()
    reserves = conn.execute(
        """
        SELECT c.full_name, c.crew_role, c.qualification, c.base_station, c.availability
        FROM crew_member AS c
        WHERE NOT EXISTS (SELECT 1 FROM crew_assignment AS a
                           WHERE a.crew_id = c.crew_id AND a.assignment_status = 'ACTIVE')
        ORDER BY c.crew_role, c.full_name
        """
    ).fetchall()
    return render_template("crew/roster.html", conflicts=conflicts, assignments=assignments, reserves=reserves)


@bp.get("/conflicts/<uuid:alert_id>")
@role_required("CREW_SCHEDULER")
def review_conflict(alert_id):
    conn = get_db()
    target = crew_rest.conflict(conn, str(alert_id))
    if target is None:
        abort(404)
    if not crew_rest.actionable(target, now_ts()):
        flash("This crew conflict is no longer open for reassignment.", "info")
        return redirect(url_for("crew.roster"))

    candidates = evaluate_candidates(conn, target)
    return render_template("crew/conflict.html", target=target, revision=crew_rest.review_revision(target),
                           summary=_conflict_summary(target, now_ts()),
                           candidates=candidates, eligible=[pilot for pilot in candidates if pilot.eligible])


@bp.post("/conflicts/<uuid:alert_id>/replace")
@role_required("CREW_SCHEDULER")
def replace_crew(alert_id):
    conn = get_db()
    # Exactly one pilot, and it must read as a record id. Whether that pilot is
    # a legal replacement is decided inside the transaction, not by the form.
    candidate_ids = request.form.getlist("candidate_id")
    candidate_id = record_id(candidate_ids[0]) if len(candidate_ids) == 1 else None
    revision = tuple(request.form.get(field) for field in ("assignment_version", "flight_version", "event_id"))
    with transaction(conn):
        refusal = crew_rest.confirm_replacement(conn, str(alert_id), candidate_id, revision, g.user, now_ts())

    if refusal is None:
        flash("Replacement assigned. The crew rest conflict is resolved.", "success")
        return redirect(url_for("crew.roster"), code=303)
    if refusal == "assignment_closed":
        flash("This crew conflict is no longer open for reassignment.", "error")
        return redirect(url_for("crew.roster"), code=303)
    if refusal == "stale_review":
        flash("The assignment changed while you were reviewing it. Review the current options.", "error")
    elif refusal == "invalid_candidate" and candidate_id is None:
        flash("Choose one replacement pilot from the list.", "error")
    else:
        flash("That pilot is unavailable for this assignment. Review the current options.", "error")
    return redirect(url_for("crew.review_conflict", alert_id=alert_id), code=303)
