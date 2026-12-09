"""Reconcile crew conflicts and assignments inside operational transactions."""
import json

from . import audit
from .crew_eligibility import MINIMUM_REST, RULESET_VERSION, duration_text, evaluate_candidates, flight_duty
from .db import from_ts, new_id, now_ts, to_ts
from .events import record_event


def _open_conflict(conn, assignment_id):
    return conn.execute(
        """SELECT a.alert_id, e.payload
           FROM ops_alert AS a LEFT JOIN operational_event AS e ON e.event_id = a.event_id
           WHERE a.assignment_id = ? AND a.alert_type = 'CREW_REST_CONFLICT'
             AND a.target_role = 'CREW_SCHEDULER' AND a.alert_status = 'OPEN'""",
        (assignment_id,),
    ).fetchone()


def _resolve_alert(conn, alert_id, actor):
    conn.execute(
        """UPDATE ops_alert SET alert_status = 'RESOLVED', resolved_at = ?, resolved_by = ?
           WHERE alert_id = ?""",
        (now_ts(), actor["user_id"], alert_id),
    )


def _record_change(conn, assignment, event_type, action, detail, actor, source, correlation):
    assignment_id = assignment["assignment_id"]
    payload = {"flight_id": assignment["flight_id"], "crew_id": assignment["crew_id"],
               "assigned_role": assignment["assigned_role"], "actor_user_id": actor["user_id"],
               **source, **detail}
    event_id = record_event(conn, event_type, "crew", "crew_assignment", assignment_id,
                            assignment["version"] + 1, payload, correlation)
    audit.record(conn, action, "crew_assignment", "SUCCESS", actor, assignment_id,
                 payload, correlation)
    return event_id


def _align_duty_with_delay(conn, assignment, actor, source, correlation):
    report, release = flight_duty(assignment)
    report, release = to_ts(report), to_ts(release)
    if (report, release) == (assignment["duty_start"], assignment["duty_end"]):
        return assignment
    conn.execute(
        """UPDATE crew_assignment SET duty_start = ?, duty_end = ?, version = version + 1
           WHERE assignment_id = ?""",
        (report, release, assignment["assignment_id"]),
    )
    _record_change(conn, assignment, "CrewAssignmentChanged", "CREW_DUTY_SHIFTED",
                   {"reason": "flight_delayed", "old_duty_start": assignment["duty_start"],
                    "old_duty_end": assignment["duty_end"], "duty_start": report, "duty_end": release},
                   actor, source, correlation)
    return dict(assignment, duty_start=report, duty_end=release, version=assignment["version"] + 1)


def _cancel_duty(conn, assignment, actor, source, correlation):
    assignment_id = assignment["assignment_id"]
    conn.execute(
        """UPDATE crew_assignment SET assignment_status = 'CANCELLED', version = version + 1
           WHERE assignment_id = ?""",
        (assignment_id,),
    )
    alert = _open_conflict(conn, assignment_id)
    detail = {"reason": "flight_cancelled", "assignment_status": "CANCELLED"}
    if alert is not None:
        _resolve_alert(conn, alert["alert_id"], actor)
        detail["resolved_alert_id"] = alert["alert_id"]
    _record_change(conn, assignment, "CrewAssignmentChanged", "CREW_DUTY_CANCELLED",
                   detail, actor, source, correlation)
    _clear_gap(conn, assignment_id, actor, correlation, "flight_cancelled")


def _flag_conflict(conn, duty, previous, rest, alert, actor, source, correlation):
    assignment_id = duty["assignment_id"]
    rest_seconds = int(rest.total_seconds())
    evidence = {"reason": "insufficient_rest", "ruleset_version": RULESET_VERSION,
                "previous_assignment_id": previous["assignment_id"],
                "previous_flight_id": previous["flight_id"], "previous_release": previous["duty_end"],
                "duty_start": duty["duty_start"], "rest_seconds": rest_seconds,
                "required_rest_seconds": int(MINIMUM_REST.total_seconds())}
    if alert is not None and duty["compliance_status"] == "CONFLICT":
        recorded = json.loads(alert["payload"] or "{}")
        if all(recorded.get(key) == value for key, value in evidence.items()):
            return

    conn.execute(
        """UPDATE crew_assignment SET compliance_status = 'CONFLICT', ruleset_version = ?,
           version = version + 1 WHERE assignment_id = ?""",
        (RULESET_VERSION, assignment_id),
    )
    event_id = _record_change(conn, duty, "CrewConflict", "CREW_REST_CONFLICT", evidence,
                              actor, source, correlation)
    seat = duty["assigned_role"].replace("_", " ").lower()
    target = f"{duty['flight_number']} {seat} duty"
    if rest_seconds < 0:
        timing = (f"reports for {target} {duration_text(-rest_seconds)} before release "
                  f"from {previous['flight_number']}")
    else:
        timing = f"has {duration_text(rest_seconds)} of rest before {target}"
    minimum = duration_text(evidence["required_rest_seconds"])
    message = f"{duty['full_name']} {timing}. At least {minimum} of rest are required."
    if alert is None:
        conn.execute(
            """INSERT INTO ops_alert
               (alert_id, alert_type, target_role, flight_id, assignment_id, event_id, message, created_at)
               VALUES (?, 'CREW_REST_CONFLICT', 'CREW_SCHEDULER', ?, ?, ?, ?, ?)""",
            (new_id(), duty["flight_id"], assignment_id, event_id, message, now_ts()),
        )
    else:
        conn.execute("UPDATE ops_alert SET event_id = ?, message = ? WHERE alert_id = ?",
                     (event_id, message, alert["alert_id"]))


def _clear_conflict(conn, duty, rest, alert, actor, source, correlation):
    conn.execute(
        """UPDATE crew_assignment SET compliance_status = 'LEGAL', ruleset_version = ?,
           version = version + 1 WHERE assignment_id = ?""",
        (RULESET_VERSION, duty["assignment_id"]),
    )
    _resolve_alert(conn, alert["alert_id"], actor)
    _record_change(conn, duty, "CrewAssignmentChanged", "CREW_REST_CONFLICT_CLEARED",
                   {"reason": "rest_restored", "resolved_alert_id": alert["alert_id"],
                    "ruleset_version": RULESET_VERSION, "compliance_status": "LEGAL",
                    "rest_seconds": int(rest.total_seconds()) if rest is not None else None},
                   actor, source, correlation)
    _clear_gap(conn, duty["assignment_id"], actor, correlation, "rest_restored")


def _check_roster(conn, crew_id, actor, source, correlation):
    duties = conn.execute(
        """SELECT a.*, f.flight_number, f.flight_status, f.estimated_departure, f.estimated_arrival,
                  c.full_name FROM crew_assignment AS a
           JOIN flight AS f ON f.flight_id = a.flight_id
           JOIN crew_member AS c ON c.crew_id = a.crew_id
           WHERE a.crew_id = ? AND a.assignment_status = 'ACTIVE' AND f.flight_status <> 'CANCELLED'
           ORDER BY f.scheduled_departure, f.flight_id""",
        (crew_id,),
    ).fetchall()
    previous = None
    for duty in duties:
        # A Stage 3 database can already have revised estimates and the original duty times.
        if duty["flight_status"] == "DELAYED":
            duty = _align_duty_with_delay(conn, duty, actor, source, correlation)
        rest = from_ts(duty["duty_start"]) - from_ts(previous["duty_end"]) if previous else None
        alert = _open_conflict(conn, duty["assignment_id"])
        if rest is not None and rest < MINIMUM_REST:
            _flag_conflict(conn, duty, previous, rest, alert, actor, source, correlation)
        elif alert is not None:
            _clear_conflict(conn, duty, rest, alert, actor, source, correlation)
        # Preserve roster order and account for a delay that runs into several later duties.
        if previous is None or duty["duty_end"] > previous["duty_end"]:
            previous = duty


def reconcile_flight_change(conn, flight_id, status, *, actor, flight_event, correlation):
    """Shift or cancel duties, then reconcile rest across each affected pilot's roster."""
    assignments = conn.execute(
        "SELECT * FROM crew_assignment WHERE flight_id = ? AND assignment_status = 'ACTIVE'",
        (flight_id,),
    ).fetchall()
    source = {"source_flight_event_id": flight_event}
    if status == "CANCELLED":
        for assignment in assignments:
            _cancel_duty(conn, assignment, actor, source, correlation)
    for assignment in assignments:
        _check_roster(conn, assignment["crew_id"], actor, source, correlation)
    reconcile_coverage_gaps(conn, actor, correlation, now_ts())


_CONFLICTS = """
    SELECT a.*, x.alert_id, x.message, x.alert_status, c.full_name,
           x.event_id AS conflict_event_id, e.payload AS conflict_evidence,
           f.flight_number, f.flight_status, f.origin, f.destination,
           f.aircraft_type, f.scheduled_departure, f.estimated_departure, f.estimated_arrival,
           f.version AS flight_version
    FROM ops_alert AS x
    JOIN crew_assignment AS a ON a.assignment_id = x.assignment_id AND a.flight_id = x.flight_id
    JOIN crew_member AS c ON c.crew_id = a.crew_id
    JOIN flight AS f ON f.flight_id = a.flight_id
    LEFT JOIN operational_event AS e ON e.event_id = x.event_id
    WHERE x.alert_type = 'CREW_REST_CONFLICT' AND x.target_role = 'CREW_SCHEDULER'
"""


def conflict(conn, alert_id):
    return conn.execute(_CONFLICTS + " AND x.alert_id = ?", (alert_id,)).fetchone()


def open_conflicts(conn):
    return conn.execute(_CONFLICTS + " AND x.alert_status = 'OPEN'"
                        " ORDER BY f.estimated_departure, a.assigned_role, x.alert_id").fetchall()


def actionable(target, at):
    return (target["alert_status"] == "OPEN" and target["assignment_status"] == "ACTIVE"
            and target["compliance_status"] == "CONFLICT"
            and target["flight_status"] in {"ON_TIME", "DELAYED"}
            and to_ts(flight_duty(target)[0]) > at)


def review_revision(target):
    return str(target["version"]), str(target["flight_version"]), target["conflict_event_id"] or ""


def _open_gap(conn, assignment_id):
    return conn.execute(
        """SELECT alert_id, event_id FROM ops_alert WHERE assignment_id = ?
           AND alert_type = 'CREW_GAP' AND target_role = 'DISPATCHER' AND alert_status = 'OPEN'""",
        (assignment_id,),
    ).fetchone()


def _clear_gap(conn, assignment_id, actor, correlation, reason):
    gap = _open_gap(conn, assignment_id)
    if gap is not None:
        _resolve_alert(conn, gap["alert_id"], actor)
        audit.record(conn, "CREW_GAP_CLEARED", "ops_alert", "SUCCESS", actor, gap["alert_id"],
                     {"assignment_id": assignment_id, "reason": reason}, correlation)


def reconcile_coverage_gaps(conn, actor, correlation, at):
    """Recheck every open conflict under the caller's write lock after a roster change."""
    for target in open_conflicts(conn):
        assignment_id = target["assignment_id"]
        if not actionable(target, at):
            _clear_gap(conn, assignment_id, actor, correlation, "assignment_no_longer_actionable")
            continue
        if any(candidate.eligible for candidate in evaluate_candidates(conn, target)):
            _clear_gap(conn, assignment_id, actor, correlation, "replacement_available")
            continue

        gap = _open_gap(conn, assignment_id)
        if gap is not None:
            if gap["event_id"] != target["conflict_event_id"]:
                conn.execute("UPDATE ops_alert SET event_id = ? WHERE alert_id = ?",
                             (target["conflict_event_id"], gap["alert_id"]))
            continue

        alert_id = new_id()
        seat = target["assigned_role"].replace("_", " ").lower()
        message = f"{target['flight_number']} {seat} coverage gap. No eligible replacement is available."
        conn.execute(
            """INSERT INTO ops_alert
               (alert_id, alert_type, target_role, flight_id, assignment_id, event_id, message, created_at)
               VALUES (?, 'CREW_GAP', 'DISPATCHER', ?, ?, ?, ?, ?)""",
            (alert_id, target["flight_id"], assignment_id, target["conflict_event_id"], message, at),
        )
        audit.record(conn, "CREW_GAP_ESCALATED", "ops_alert", "SUCCESS", actor, alert_id,
                     {"assignment_id": assignment_id, "conflict_alert_id": target["alert_id"],
                      "reason": "no_eligible_replacement"}, correlation)


def _deny_replacement(conn, alert_id, actor, correlation, reason, detail=None):
    audit.record(conn, "CREW_REASSIGNMENT_DENIED", "ops_alert", "DENIED", actor, alert_id,
                 {"reason": reason, **(detail or {})}, correlation)
    return reason


def confirm_replacement(conn, alert_id, candidate_id, revision, actor, at):
    """Confirm a replacement under BEGIN IMMEDIATE. Return a refusal reason or None."""
    correlation = new_id()
    if actor["role"] != "CREW_SCHEDULER":
        return _deny_replacement(conn, alert_id, actor, correlation, "unauthorized")

    target = conflict(conn, alert_id)
    if target is None or not actionable(target, at):
        return _deny_replacement(conn, alert_id, actor, correlation, "assignment_closed")
    if revision != review_revision(target):
        return _deny_replacement(conn, alert_id, actor, correlation, "stale_review")

    candidate = next((pilot for pilot in evaluate_candidates(conn, target)
                      if pilot.crew_id == candidate_id), None)
    if candidate is None:
        return _deny_replacement(conn, alert_id, actor, correlation, "invalid_candidate")
    if not candidate.eligible:
        reconcile_coverage_gaps(conn, actor, correlation, at)
        return _deny_replacement(conn, alert_id, actor, correlation, "candidate_ineligible",
                                 {"candidate_id": candidate.crew_id, "ineligibility": candidate.reasons})

    old_id = target["assignment_id"]
    new_assignment_id = new_id()
    report, release = map(to_ts, flight_duty(target))
    conn.execute(
        """UPDATE crew_assignment SET assignment_status = 'REPLACED', version = version + 1
           WHERE assignment_id = ?""",
        (old_id,),
    )
    conn.execute(
        """INSERT INTO crew_assignment (assignment_id, flight_id, crew_id, duty_start, duty_end,
               assigned_role, compliance_status, ruleset_version, assigned_by, assigned_at)
           VALUES (?, ?, ?, ?, ?, ?, 'LEGAL', ?, ?, ?)""",
        (new_assignment_id, target["flight_id"], candidate.crew_id, report, release,
         target["assigned_role"], RULESET_VERSION, actor["user_id"], at),
    )
    _resolve_alert(conn, alert_id, actor)
    _clear_gap(conn, old_id, actor, correlation, "replacement_assigned")
    event_id = _record_change(
        conn, target, "CrewAssignmentChanged", "CREW_REASSIGNED",
        {"reason": "resolve_rest_conflict", "conflict_alert_id": alert_id, "assigned_at": at,
         "old_assignment_id": old_id, "old_crew_id": target["crew_id"],
         "old_assignment_status": "REPLACED",
         "old_duty_start": target["duty_start"], "old_duty_end": target["duty_end"],
         "new_assignment_id": new_assignment_id, "new_crew_id": candidate.crew_id,
         "new_assignment_status": "ACTIVE", "new_compliance_status": "LEGAL",
         "new_duty_start": report, "new_duty_end": release, "ruleset_version": RULESET_VERSION},
        actor, {"source_conflict_event_id": target["conflict_event_id"]}, correlation,
    )
    source = {"source_assignment_event_id": event_id}
    for crew_id in (target["crew_id"], candidate.crew_id):
        _check_roster(conn, crew_id, actor, source, correlation)
    reconcile_coverage_gaps(conn, actor, correlation, at)
    return None
