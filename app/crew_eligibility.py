"""Duty timing and replacement eligibility under P117-PROTO-0.1."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from .db import from_ts

RULESET_VERSION = "P117-PROTO-0.1"
REPORT_BEFORE_DEPARTURE = timedelta(hours=1)
RELEASE_AFTER_ARRIVAL = timedelta(minutes=30)
MINIMUM_REST = timedelta(hours=10)


def duty_period(departure: datetime, arrival: datetime) -> tuple[datetime, datetime]:
    return departure - REPORT_BEFORE_DEPARTURE, arrival + RELEASE_AFTER_ARRIVAL


def flight_duty(flight):
    return duty_period(from_ts(flight["estimated_departure"]), from_ts(flight["estimated_arrival"]))


def duration_text(seconds):
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return " ".join(f"{value} {unit if value == 1 else unit + 's'}"
                    for value, unit in ((hours, "hour"), (minutes, "minute"), (seconds, "second"))
                    if value) or "0 hours"


@dataclass(frozen=True)
class Candidate:
    crew_id: str
    full_name: str
    reasons: tuple[str, ...]

    @property
    def eligible(self) -> bool:
        return not self.reasons


def _schedule_key(flight):
    return flight["scheduled_departure"], flight["flight_id"]


def _duty_reasons(target, duties):
    report, release = flight_duty(target)
    target_key = _schedule_key(target)
    required = duration_text(int(MINIMUM_REST.total_seconds()))
    reasons = []
    previous = following = None
    previous_release = following_report = None
    for duty in duties:
        number = duty["flight_number"]
        if duty["flight_id"] == target["flight_id"]:
            reasons.append(f"Already assigned to {number}.")
            continue
        other_report, other_release = flight_duty(duty)
        if report < other_release and other_report < release:
            reasons.append(f"Duty overlaps {number}.")
        if _schedule_key(duty) < target_key:
            if previous_release is None or other_release > previous_release:
                previous, previous_release = number, other_release
        elif following_report is None or other_report < following_report:
            following, following_report = number, other_report

    if previous_release is not None and report - previous_release < MINIMUM_REST:
        if report < previous_release:
            reasons.append(f"Would report before release from {previous}.")
        else:
            gap = duration_text(int((report - previous_release).total_seconds()))
            reasons.append(f"Only {gap} of rest after {previous}. Requires {required}.")
    if following_report is not None and following_report - release < MINIMUM_REST:
        if following_report < release:
            reasons.append(f"Report for {following} is before release from the proposed duty.")
        else:
            gap = duration_text(int((following_report - release).total_seconds()))
            reasons.append(f"Only {gap} of rest before {following}. Requires {required}.")
    return reasons


def evaluate_candidates(conn, target):
    """Evaluate all other pilots against the flight and seat in an existing assignment."""
    duties = defaultdict(list)
    for duty in conn.execute(
        """SELECT a.crew_id, f.flight_id, f.flight_number, f.scheduled_departure,
                  f.estimated_departure, f.estimated_arrival
           FROM crew_assignment AS a JOIN flight AS f ON f.flight_id = a.flight_id
           WHERE a.assignment_status = 'ACTIVE' AND f.flight_status <> 'CANCELLED'
             AND a.crew_id <> ?
           ORDER BY f.scheduled_departure, f.flight_id""",
        (target["crew_id"],),
    ):
        duties[duty["crew_id"]].append(duty)

    candidates = []
    for pilot in conn.execute(
        """SELECT crew_id, full_name, crew_role, qualification, availability
           FROM crew_member WHERE crew_id <> ? ORDER BY (crew_role = ?) DESC, full_name, crew_id""",
        (target["crew_id"], target["assigned_role"]),
    ):
        reasons = []
        if pilot["crew_role"] != target["assigned_role"]:
            seat = target["assigned_role"].replace("_", " ").lower()
            reasons.append(f"Rank does not match the {seat} seat.")
        if pilot["qualification"] != target["aircraft_type"]:
            reasons.append(f"Not rated on the {target['aircraft_type']} (rated on {pilot['qualification']}).")
        if pilot["availability"] != "AVAILABLE":
            reasons.append(f"Pilot is {pilot['availability'].replace('_', ' ').lower()}.")
        reasons.extend(_duty_reasons(target, duties[pilot["crew_id"]]))
        candidates.append(Candidate(pilot["crew_id"], pilot["full_name"], tuple(reasons)))
    return candidates
