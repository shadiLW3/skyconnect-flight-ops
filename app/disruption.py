"""Transactional flight changes and simulated notification delivery."""
from datetime import timedelta

from flask import current_app

from . import audit, crew_rest
from .db import from_ts, new_id, now_ts, to_ts
from .events import record_event

MESSAGES = {
    "en": ("Flight {flight} is delayed. New departure: {time}. Reason: {reason}.",
           "Flight {flight} was cancelled. Reason: {reason}.", "Weather"),
    "es": ("El vuelo {flight} está retrasado. Nueva salida: {time}. Motivo: {reason}.",
           "El vuelo {flight} fue cancelado. Motivo: {reason}.", "Condiciones meteorológicas"),
    "pt": ("O voo {flight} está atrasado. Nova partida: {time}. Motivo: {reason}.",
           "O voo {flight} foi cancelado. Motivo: {reason}.", "Condições meteorológicas"),
    "ht": ("Vòl {flight} anreta. Nouvo lè depa: {time}. Rezon: {reason}.",
           "Vòl {flight} anile. Rezon: {reason}.", "Move tan"),
}


def deliver_notices(conn, flight, event_id, status, departure, reason, at):
    passengers = conn.execute(
        """SELECT DISTINCT p.* FROM passenger p JOIN booking_reference b USING (passenger_id)
           WHERE b.flight_id = ? AND b.booking_status = 'DISRUPTED'""",
        (flight["flight_id"],),
    ).fetchall()
    forced_failures = current_app.config["NOTIFICATION_FAILED_CHANNELS"]
    failures = 0
    for passenger in passengers:
        language = passenger["language_preference"]
        delay_text, cancellation_text, weather = MESSAGES[language]
        message = (delay_text if status == "DELAYED" else cancellation_text).format(
            flight=flight["flight_number"], time=from_ts(departure).strftime("%d %b %H:%M UTC"),
            reason=weather if reason.casefold() == "weather" else reason,
        )
        for channel, available in (("PUSH", True), ("SMS", bool(passenger["phone"])),
                                   ("EMAIL", bool(passenger["email"]))):
            delivered = available and channel not in forced_failures
            conn.execute(
                """INSERT INTO notification
                   (notification_id, passenger_id, flight_id, event_id, channel, language,
                    message, delivery_status, disruption_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (new_id(), passenger["passenger_id"], flight["flight_id"], event_id,
                 channel, language, message, "DELIVERED" if delivered else "FAILED", at, now_ts()),
            )
            if delivered:
                break
        else:
            failures += 1
    return len(passengers), failures


def change_flight(conn, flight, status, minutes, reason, actor):
    """Called inside the dispatcher transaction, including the local subscriber."""
    at = now_ts()
    shift = timedelta(minutes=minutes)
    departure = (to_ts(from_ts(flight["scheduled_departure"]) + shift)
                 if status == "DELAYED" else flight["estimated_departure"])
    arrival = (to_ts(from_ts(flight["scheduled_arrival"]) + shift)
               if status == "DELAYED" else flight["estimated_arrival"])
    version = flight["version"] + 1
    correlation = new_id()
    conn.execute(
        """UPDATE flight SET flight_status = ?, estimated_departure = ?, estimated_arrival = ?,
           delay_reason = ?, version = ?, updated_at = ? WHERE flight_id = ?""",
        (status, departure, arrival, reason, version, at, flight["flight_id"]),
    )
    conn.execute(
        """UPDATE booking_reference SET booking_status = 'DISRUPTED', boarding_pass_code = NULL,
           updated_at = ?, version = version + 1 WHERE flight_id = ? AND booking_status = 'CONFIRMED'""",
        (at, flight["flight_id"]),
    )
    payload = {"old_status": flight["flight_status"], "status": status, "reason": reason,
               "old_estimated_departure": flight["estimated_departure"],
               "estimated_departure": departure, "estimated_arrival": arrival}
    event = record_event(conn, "FlightChanged", "dispatch", "flight", flight["flight_id"],
                         version, payload, correlation)
    count, failures = deliver_notices(conn, flight, event, status, departure, reason, at)
    crew_rest.reconcile_flight_change(conn, flight["flight_id"], status,
                                     actor=actor, flight_event=event, correlation=correlation)
    conn.execute("UPDATE operational_event SET published_at = ? WHERE event_id = ?", (now_ts(), event))
    if failures:
        record_event(conn, "NotificationFailed", "notifications", "flight", flight["flight_id"],
                     version, {"failed_passengers": failures}, correlation)
    audit.record(conn, "FLIGHT_CHANGED", "flight", "SUCCESS", actor, flight["flight_id"],
                 {**payload, "affected_passengers": count, "failed_passengers": failures}, correlation)
    return count, failures


def reconcile_recorded_delay(conn, flight, actor):
    """Recheck the roster for a stored delay without replaying passenger delivery."""
    event = conn.execute(
        """SELECT event_id, correlation_id FROM operational_event
           WHERE aggregate_type = 'flight' AND aggregate_id = ? AND aggregate_version = ?
             AND event_type = 'FlightChanged'""",
        (flight["flight_id"], flight["version"]),
    ).fetchone()
    if event is not None:
        crew_rest.reconcile_flight_change(conn, flight["flight_id"], flight["flight_status"],
                                         actor=actor, flight_event=event["event_id"],
                                         correlation=event["correlation_id"])
