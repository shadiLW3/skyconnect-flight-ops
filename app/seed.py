"""Synthetic demo data.

Nothing in this file describes a real person, booking, flight or crew
member. Names are invented, e-mail addresses use the reserved example.com
and .test domains, and phone numbers use the 555-01xx range reserved for
fiction.

All flight times are relative to the moment the database is seeded, so the
schedule is always "today". Run ``python manage.py reset-db`` before a demo.
"""
from __future__ import annotations

import random
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Optional

from werkzeug.security import generate_password_hash

from .db import to_ts, transaction, utc_now

_NAMESPACE = uuid.UUID("5c1f6f0e-3d0b-4c57-9d51-0a1b2c3d4e5f")

# PBKDF2 is available in every Python build. Werkzeug's default (scrypt) is
# missing from some macOS system Pythons, which would break setup there.
PASSWORD_METHOD = "pbkdf2:sha256:600000"

# Prototype crew-rest ruleset identifier stored on every assignment.
RULESET_VERSION = "P117-PROTO-0.1"

# A pilot's duty period around a flight: report one hour before departure,
# released thirty minutes after arrival.
REPORT_BEFORE_DEPARTURE = timedelta(minutes=60)
RELEASE_AFTER_ARRIVAL = timedelta(minutes=30)

SEATS_PER_AIRCRAFT = 76

# Demo sign-in accounts (synthetic). Passwords are stored only as hashes.
DEMO_STAFF = [
    # key, e-mail, password, role, display name
    ("dispatcher", "dispatch@skyconnect.test", "Dispatch-Demo-412", "DISPATCHER", "Dana Whitlock (Dispatch)"),
    ("scheduler", "crew@skyconnect.test", "CrewSched-Demo-412", "CREW_SCHEDULER", "Sam Okafor (Crew Scheduling)"),
]
DEMO_PASSENGER_PASSWORD = "Passenger-Demo-412"
DEMO_PASSENGERS = [
    # name, e-mail, language, booked flight
    ("Avery Collins", "avery.collins@example.com", "en", "SC101"),
    ("Lucia Ferrer", "lucia.ferrer@example.com", "es", "SC101"),
    ("Rafael Moura", "rafael.moura@example.com", "pt", "SC101"),
    ("Nadege Pierre", "nadege.pierre@example.com", "ht", "SC101"),
    ("Jordan Blake", "jordan.blake@example.com", "en", "SC210"),
]

FLIGHTS = [
    # number, origin, destination, aircraft, departs (hours from now), block hours, gate, seats sold
    ("SC101", "MIA", "ATL", "E175", 3.0, 2.0, "D12", 58),   # the flight the demo delays
    ("SC103", "MIA", "ATL", "E175", 6.0, 2.0, "D14", 41),   # alternative with plenty of seats
    ("SC105", "MIA", "ATL", "E175", 9.0, 2.0, "D12", 75),   # alternative with one seat left
    ("SC107", "MIA", "ATL", "E175", 12.0, 2.0, "D16", 76),  # alternative that is full
    ("SC210", "MIA", "JFK", "E175", 4.0, 3.0, "D21", 52),
    ("SC212", "MIA", "JFK", "E175", 8.5, 3.0, "D21", 30),
    ("SC330", "MIA", "SJU", "E175", 5.0, 2.5, "D05", 44),
    ("SC402", "ATL", "MIA", "E175", 17.0, 2.0, "B07", 37),  # next-morning return for SC101's captain
]

CREW = [
    # key, name, role, type rating, base, availability
    ("C1", "Elena Marlowe", "CAPTAIN", "E175", "MIA", "AVAILABLE"),     # flies SC101 then SC402
    ("C2", "Tomas Ibarra", "CAPTAIN", "E175", "ATL", "AVAILABLE"),      # rested reserve
    ("C3", "Priya Nand", "CAPTAIN", "E175", "MIA", "AVAILABLE"),        # on SC212: too little rest for SC402
    ("C4", "Marcus Oyelaran", "CAPTAIN", "A220", "ATL", "AVAILABLE"),   # not rated on the E175
    ("C5", "Hannah Lindqvist", "CAPTAIN", "E175", "ATL", "ON_LEAVE"),
    ("C6", "Victor Asante", "CAPTAIN", "E175", "MIA", "AVAILABLE"),
    ("C7", "Ingrid Solheim", "CAPTAIN", "E175", "MIA", "AVAILABLE"),
    ("C8", "Diego Fontana", "CAPTAIN", "E175", "MIA", "AVAILABLE"),
    ("C9", "Mei Tanaka", "CAPTAIN", "E175", "MIA", "AVAILABLE"),
    ("C10", "Owen Gallagher", "CAPTAIN", "E175", "MIA", "AVAILABLE"),
    ("F1", "Jonah Reyes", "FIRST_OFFICER", "E175", "MIA", "AVAILABLE"),
    ("F2", "Amara Diallo", "FIRST_OFFICER", "E175", "ATL", "AVAILABLE"),
    ("F3", "Leo Brandt", "FIRST_OFFICER", "E175", "MIA", "AVAILABLE"),
    ("F4", "Sofia Marin", "FIRST_OFFICER", "E175", "MIA", "AVAILABLE"),
    ("F5", "Kofi Mensah", "FIRST_OFFICER", "E175", "MIA", "AVAILABLE"),
    ("F6", "Noor Haddad", "FIRST_OFFICER", "E175", "MIA", "AVAILABLE"),
    ("F7", "Elliot Vance", "FIRST_OFFICER", "E175", "MIA", "AVAILABLE"),
    ("F8", "Camila Duarte", "FIRST_OFFICER", "E175", "MIA", "AVAILABLE"),
]

ROSTER = {
    # flight: (captain, first officer)
    "SC101": ("C1", "F1"),
    "SC103": ("C6", "F3"),
    "SC105": ("C7", "F4"),
    "SC107": ("C8", "F5"),
    "SC210": ("C9", "F6"),
    "SC212": ("C3", "F7"),
    "SC330": ("C10", "F8"),
    "SC402": ("C1", "F2"),
}

_FIRST_NAMES = [
    "Ada", "Ben", "Carmen", "Dmitri", "Esme", "Farid", "Gia", "Hugo", "Imani", "Jules",
    "Kira", "Luca", "Mira", "Nico", "Odette", "Pablo", "Quinn", "Rosa", "Silas", "Talia",
    "Uri", "Vera", "Wes", "Yara",
]
_LAST_NAMES = [
    "Abbott", "Barros", "Castell", "Dervish", "Eklund", "Fonseca", "Garnier", "Holt", "Ivers",
    "Jansen", "Kessler", "Lombardi", "Marchetti", "Novak", "Oduya", "Prescott", "Quiroga",
    "Rasmussen", "Sorel", "Teague", "Umber", "Valdes", "Winslow", "Zamora",
]
# Roughly the mix from the case study: about 38% of passengers do not speak English.
_LANGUAGES = ["en"] * 62 + ["es"] * 24 + ["pt"] * 8 + ["ht"] * 6
_LOCATOR_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def stable_id(kind: str, key: str) -> str:
    """Same input, same UUID: seeded records keep their ids across resets."""
    return str(uuid.uuid5(_NAMESPACE, f"{kind}:{key}"))


def _next_full_hour(moment: datetime) -> datetime:
    return moment.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)


def seed(conn: sqlite3.Connection, now: Optional[datetime] = None) -> dict:
    """Fill an empty schema with the demo scenario. Returns row counts."""
    now = now or utc_now()
    created = to_ts(now)
    base = _next_full_hour(now)
    rng = random.Random(412)

    scheduler_id = stable_id("user", "scheduler")
    flight_ids = {number: stable_id("flight", number) for number, *_ in FLIGHTS}
    demo_by_flight: dict = {}
    for name, email, language, flight in DEMO_PASSENGERS:
        demo_by_flight.setdefault(flight, []).append((name, email, language))

    generated_names = [f"{first} {last}" for first in _FIRST_NAMES for last in _LAST_NAMES]
    rng.shuffle(generated_names)
    used_locators: set = set()
    passenger_count = 0

    def add_passenger(name: str, email: str, language: str) -> str:
        nonlocal passenger_count
        passenger_count += 1
        passenger_id = stable_id("passenger", email)
        phone = f"+1305555{100 + passenger_count % 100:04d}"
        conn.execute(
            "INSERT INTO passenger (passenger_id, full_name, email, phone, language_preference, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (passenger_id, name, email, phone, language, created),
        )
        return passenger_id

    def new_locator() -> str:
        while True:
            locator = "".join(rng.choice(_LOCATOR_ALPHABET) for _ in range(6))
            if locator not in used_locators:
                used_locators.add(locator)
                return locator

    with transaction(conn):
        # Staff accounts.
        for key, email, password, role, display_name in DEMO_STAFF:
            conn.execute(
                "INSERT INTO app_user (user_id, email, password_hash, role, display_name, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (stable_id("user", key), email,
                 generate_password_hash(password, method=PASSWORD_METHOD), role, display_name, created),
            )

        # Flights and the reservation system's inventory for each.
        for number, origin, destination, aircraft, dep_hours, block_hours, gate, sold in FLIGHTS:
            departure = base + timedelta(hours=dep_hours)
            arrival = departure + timedelta(hours=block_hours)
            conn.execute(
                "INSERT INTO flight (flight_id, flight_number, origin, destination, aircraft_type,"
                " scheduled_departure, scheduled_arrival, estimated_departure, estimated_arrival,"
                " gate, flight_status, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ON_TIME', ?)",
                (flight_ids[number], number, origin, destination, aircraft,
                 to_ts(departure), to_ts(arrival), to_ts(departure), to_ts(arrival), gate, created),
            )
            conn.execute(
                "INSERT INTO ext_seat_inventory (flight_id, seats_total, seats_sold) VALUES (?, ?, ?)",
                (flight_ids[number], SEATS_PER_AIRCRAFT, sold),
            )

        # Passengers and one booking each: the named demo passengers first,
        # then generated passengers until the flight's sold count is reached.
        demo_password_hash = generate_password_hash(DEMO_PASSENGER_PASSWORD, method=PASSWORD_METHOD)
        booking_count = 0
        for number, *_rest, sold in FLIGHTS:
            travellers = []
            for name, email, language in demo_by_flight.get(number, []):
                passenger_id = add_passenger(name, email, language)
                conn.execute(
                    "INSERT INTO app_user (user_id, email, password_hash, role, display_name,"
                    " passenger_id, created_at) VALUES (?, ?, ?, 'PASSENGER', ?, ?, ?)",
                    (stable_id("user", email), email, demo_password_hash, name, passenger_id, created),
                )
                travellers.append(passenger_id)
            while len(travellers) < sold:
                name = generated_names.pop()
                email = f"pax{passenger_count + 1:04d}@example.com"
                travellers.append(add_passenger(name, email, rng.choice(_LANGUAGES)))
            for passenger_id in travellers:
                booking_count += 1
                conn.execute(
                    "INSERT INTO booking_reference (booking_id, passenger_id, flight_id,"
                    " external_booking_ref, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (stable_id("booking", f"{number}:{passenger_id}"), passenger_id,
                     flight_ids[number], new_locator(), created, created),
                )

        # Crew and the starting roster.
        for key, name, role, rating, station, availability in CREW:
            conn.execute(
                "INSERT INTO crew_member (crew_id, full_name, crew_role, qualification, base_station,"
                " availability, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (stable_id("crew", key), name, role, rating, station, availability, created),
            )
        assignment_count = 0
        for number, _o, _d, _a, dep_hours, block_hours, _g, _s in FLIGHTS:
            departure = base + timedelta(hours=dep_hours)
            arrival = departure + timedelta(hours=block_hours)
            for crew_key, role in zip(ROSTER[number], ("CAPTAIN", "FIRST_OFFICER")):
                assignment_count += 1
                conn.execute(
                    "INSERT INTO crew_assignment (assignment_id, flight_id, crew_id, duty_start, duty_end,"
                    " assigned_role, compliance_status, ruleset_version, assigned_by, assigned_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, 'LEGAL', ?, ?, ?)",
                    (stable_id("assignment", f"{number}:{crew_key}"), flight_ids[number],
                     stable_id("crew", crew_key), to_ts(departure - REPORT_BEFORE_DEPARTURE),
                     to_ts(arrival + RELEASE_AFTER_ARRIVAL), role, RULESET_VERSION, scheduler_id, created),
                )

        summary = {
            "flights": len(FLIGHTS),
            "passengers": passenger_count,
            "bookings": booking_count,
            "crew_members": len(CREW),
            "crew_assignments": assignment_count,
            "login_accounts": len(DEMO_STAFF) + len(DEMO_PASSENGERS),
        }
        conn.execute(
            "INSERT INTO audit_log (actor_label, action, entity_type, outcome, detail, created_at)"
            " VALUES ('system', 'SEED_DATABASE', 'database', 'SUCCESS', ?, ?)",
            (str(summary).replace("'", '"'), created),
        )
    return summary
