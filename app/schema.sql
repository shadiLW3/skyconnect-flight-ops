-- SkyConnect prototype schema (SQLite).
--
-- Follows the Assignment 3 logical model (Figure 3): Passenger, Flight,
-- Booking_Reference, Rebooking, Crew_Member, Crew_Assignment,
-- Operational_Event and Audit_Log, plus the tables the prototype needs to
-- run on its own (login accounts, the stand-in for the reservation system's
-- seat inventory, passenger notifications and staff alerts).
--
-- Type mapping from the Assignment 3 PostgreSQL design:
--   UUID        -> TEXT
--   TIMESTAMPTZ -> TEXT, always UTC, always "YYYY-MM-DDTHH:MM:SSZ"
-- Every timestamp uses that one format so plain string comparison orders
-- them correctly. Each timestamp column carries a named CHECK that accepts a
-- value only if SQLite's own strftime() reproduces it exactly, which rejects
-- any other layout and any impossible date. Two extra terms close what
-- SQLite's parser lets through: a signed year (length must be 20) and
-- "24:00:00" (the hour must be below 24). NULL passes the check, so whether
-- a column may be empty is still decided by NOT NULL alone.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------- people

CREATE TABLE passenger (
    passenger_id        TEXT PRIMARY KEY,
    full_name           TEXT NOT NULL CHECK (length(trim(full_name)) BETWEEN 1 AND 120),
    email               TEXT NOT NULL UNIQUE,
    phone               TEXT,
    -- FR-PAX-04: English, Spanish, Portuguese, Haitian Creole
    language_preference TEXT NOT NULL DEFAULT 'en'
                        CHECK (language_preference IN ('en', 'es', 'pt', 'ht')),
    -- FR-PAX-05: passenger controls whether their data is used for rebooking offers
    consent_rebooking   INTEGER NOT NULL DEFAULT 1 CHECK (consent_rebooking IN (0, 1)),
    created_at          TEXT NOT NULL CONSTRAINT passenger_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24')
);

CREATE TABLE crew_member (
    crew_id       TEXT PRIMARY KEY,
    full_name     TEXT NOT NULL CHECK (length(trim(full_name)) BETWEEN 1 AND 120),
    crew_role     TEXT NOT NULL CHECK (crew_role IN ('CAPTAIN', 'FIRST_OFFICER')),
    qualification TEXT NOT NULL,            -- aircraft type the pilot is current on
    base_station  TEXT NOT NULL CHECK (length(base_station) = 3),
    availability  TEXT NOT NULL DEFAULT 'AVAILABLE'
                  CHECK (availability IN ('AVAILABLE', 'ON_LEAVE', 'SICK')),
    created_at    TEXT NOT NULL CONSTRAINT crew_member_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24')
);

-- Login accounts. A PASSENGER account must point at exactly one passenger
-- record; staff accounts must not point at any.
CREATE TABLE app_user (
    user_id       TEXT PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('PASSENGER', 'DISPATCHER', 'CREW_SCHEDULER')),
    display_name  TEXT NOT NULL,
    passenger_id  TEXT UNIQUE REFERENCES passenger (passenger_id),
    failed_logins INTEGER NOT NULL DEFAULT 0 CHECK (failed_logins >= 0),
    locked_until  TEXT CONSTRAINT app_user_locked_until_utc CHECK (locked_until IS strftime('%Y-%m-%dT%H:%M:%SZ', locked_until) AND length(locked_until) = 20 AND substr(locked_until, 12, 2) < '24'),
    created_at    TEXT NOT NULL CONSTRAINT app_user_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24'),
    CHECK ((role = 'PASSENGER') = (passenger_id IS NOT NULL))
);

-- Server-side record of each sign-in. The browser cookie holds only a random
-- key; this table holds its SHA-256, so the database never contains a value
-- that could be replayed as a cookie. Signing out (or the idle timeout) ends
-- the row, and an ended session is refused even if a copy of the cookie
-- still exists somewhere.
CREATE TABLE user_session (
    session_key_hash TEXT PRIMARY KEY,
    user_id          TEXT NOT NULL REFERENCES app_user (user_id),
    created_at       TEXT NOT NULL CONSTRAINT user_session_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24'),
    last_seen_at     TEXT NOT NULL CONSTRAINT user_session_last_seen_at_utc CHECK (last_seen_at IS strftime('%Y-%m-%dT%H:%M:%SZ', last_seen_at) AND length(last_seen_at) = 20 AND substr(last_seen_at, 12, 2) < '24'),
    ended_at         TEXT CONSTRAINT user_session_ended_at_utc CHECK (ended_at IS strftime('%Y-%m-%dT%H:%M:%SZ', ended_at) AND length(ended_at) = 20 AND substr(ended_at, 12, 2) < '24'),
    end_reason       TEXT CHECK (end_reason IN ('SIGNED_OUT', 'IDLE_TIMEOUT')),
    CHECK ((ended_at IS NULL) = (end_reason IS NULL))
);
CREATE INDEX ix_session_user ON user_session (user_id, ended_at);

-- --------------------------------------------------------------- flights

CREATE TABLE flight (
    flight_id           TEXT PRIMARY KEY,
    flight_number       TEXT NOT NULL,
    origin              TEXT NOT NULL CHECK (length(origin) = 3),
    destination         TEXT NOT NULL CHECK (length(destination) = 3),
    aircraft_type       TEXT NOT NULL,
    scheduled_departure TEXT NOT NULL CONSTRAINT flight_scheduled_departure_utc CHECK (scheduled_departure IS strftime('%Y-%m-%dT%H:%M:%SZ', scheduled_departure) AND length(scheduled_departure) = 20 AND substr(scheduled_departure, 12, 2) < '24'),
    scheduled_arrival   TEXT NOT NULL CONSTRAINT flight_scheduled_arrival_utc CHECK (scheduled_arrival IS strftime('%Y-%m-%dT%H:%M:%SZ', scheduled_arrival) AND length(scheduled_arrival) = 20 AND substr(scheduled_arrival, 12, 2) < '24'),
    estimated_departure TEXT NOT NULL CONSTRAINT flight_estimated_departure_utc CHECK (estimated_departure IS strftime('%Y-%m-%dT%H:%M:%SZ', estimated_departure) AND length(estimated_departure) = 20 AND substr(estimated_departure, 12, 2) < '24'),
    estimated_arrival   TEXT NOT NULL CONSTRAINT flight_estimated_arrival_utc CHECK (estimated_arrival IS strftime('%Y-%m-%dT%H:%M:%SZ', estimated_arrival) AND length(estimated_arrival) = 20 AND substr(estimated_arrival, 12, 2) < '24'),
    gate                TEXT,
    flight_status       TEXT NOT NULL DEFAULT 'ON_TIME'
                        CHECK (flight_status IN ('ON_TIME', 'DELAYED', 'CANCELLED', 'DEPARTED')),
    delay_reason        TEXT,
    -- Optimistic concurrency: every change bumps this, and it is the
    -- per-aggregate version carried on the events (AD-02).
    version             INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    updated_at          TEXT NOT NULL CONSTRAINT flight_updated_at_utc CHECK (updated_at IS strftime('%Y-%m-%dT%H:%M:%SZ', updated_at) AND length(updated_at) = 20 AND substr(updated_at, 12, 2) < '24'),
    UNIQUE (flight_number, scheduled_departure),
    CHECK (origin <> destination),
    CHECK (scheduled_arrival > scheduled_departure),
    CHECK (estimated_arrival > estimated_departure),
    CHECK (flight_status <> 'DELAYED'
           OR (delay_reason IS NOT NULL AND estimated_departure > scheduled_departure)),
    CHECK (flight_status <> 'CANCELLED' OR delay_reason IS NOT NULL)
);

-- Stand-in for the external reservation system (Sabre / Amadeus), which
-- stays authoritative for seat inventory (Assignment 3, assumption A1).
-- Only the reservation adapter reads or writes this table. The last CHECK
-- means the database itself refuses to oversell a flight.
CREATE TABLE ext_seat_inventory (
    flight_id   TEXT PRIMARY KEY REFERENCES flight (flight_id),
    seats_total INTEGER NOT NULL CHECK (seats_total > 0),
    seats_sold  INTEGER NOT NULL DEFAULT 0 CHECK (seats_sold >= 0),
    CHECK (seats_sold <= seats_total)
);

-- -------------------------------------------------------------- bookings

CREATE TABLE booking_reference (
    booking_id           TEXT PRIMARY KEY,
    passenger_id         TEXT NOT NULL REFERENCES passenger (passenger_id),
    flight_id            TEXT NOT NULL REFERENCES flight (flight_id),
    external_booking_ref TEXT NOT NULL UNIQUE,  -- record locator held by the reservation system
    booking_status       TEXT NOT NULL DEFAULT 'CONFIRMED'
                         CHECK (booking_status IN ('CONFIRMED', 'DISRUPTED', 'CANCELLED')),
    boarding_pass_code   TEXT,
    version              INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    created_at           TEXT NOT NULL CONSTRAINT booking_reference_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24'),
    updated_at           TEXT NOT NULL CONSTRAINT booking_reference_updated_at_utc CHECK (updated_at IS strftime('%Y-%m-%dT%H:%M:%SZ', updated_at) AND length(updated_at) = 20 AND substr(updated_at, 12, 2) < '24')
);

-- A passenger holds at most one live booking on a given flight.
CREATE UNIQUE INDEX ux_booking_live
    ON booking_reference (passenger_id, flight_id)
    WHERE booking_status <> 'CANCELLED';
CREATE INDEX ix_booking_flight ON booking_reference (flight_id, booking_status);

CREATE TABLE rebooking (
    rebooking_id          TEXT PRIMARY KEY,
    booking_id            TEXT NOT NULL REFERENCES booking_reference (booking_id),
    from_flight_id        TEXT NOT NULL REFERENCES flight (flight_id),
    to_flight_id          TEXT NOT NULL REFERENCES flight (flight_id),
    -- Sent with the request to the reservation system so a retry can never
    -- book the passenger twice.
    idempotency_key       TEXT NOT NULL UNIQUE,
    transaction_status    TEXT NOT NULL DEFAULT 'PENDING'
                          CHECK (transaction_status IN ('PENDING', 'CONFIRMED', 'FAILED')),
    external_confirmation TEXT,
    failure_reason        TEXT,
    requested_by          TEXT NOT NULL REFERENCES app_user (user_id),
    requested_at          TEXT NOT NULL CONSTRAINT rebooking_requested_at_utc CHECK (requested_at IS strftime('%Y-%m-%dT%H:%M:%SZ', requested_at) AND length(requested_at) = 20 AND substr(requested_at, 12, 2) < '24'),
    resolved_at           TEXT CONSTRAINT rebooking_resolved_at_utc CHECK (resolved_at IS strftime('%Y-%m-%dT%H:%M:%SZ', resolved_at) AND length(resolved_at) = 20 AND substr(resolved_at, 12, 2) < '24'),
    CHECK (from_flight_id <> to_flight_id),
    -- Nothing is ever recorded as confirmed unless the reservation system
    -- returned a confirmation (Assignment 3, sections 3.3 and 5.4).
    CHECK (transaction_status <> 'CONFIRMED' OR external_confirmation IS NOT NULL)
);
CREATE INDEX ix_rebooking_booking ON rebooking (booking_id);

-- ------------------------------------------------------------------ crew

-- Mirrors the sample CrewAssignment table in Assignment 3, section 4.3.1.
CREATE TABLE crew_assignment (
    assignment_id     TEXT PRIMARY KEY,
    flight_id         TEXT NOT NULL REFERENCES flight (flight_id),
    crew_id           TEXT NOT NULL REFERENCES crew_member (crew_id),
    duty_start        TEXT NOT NULL CONSTRAINT crew_assignment_duty_start_utc CHECK (duty_start IS strftime('%Y-%m-%dT%H:%M:%SZ', duty_start) AND length(duty_start) = 20 AND substr(duty_start, 12, 2) < '24'),
    duty_end          TEXT NOT NULL CONSTRAINT crew_assignment_duty_end_utc CHECK (duty_end IS strftime('%Y-%m-%dT%H:%M:%SZ', duty_end) AND length(duty_end) = 20 AND substr(duty_end, 12, 2) < '24'),
    assigned_role     TEXT NOT NULL CHECK (assigned_role IN ('CAPTAIN', 'FIRST_OFFICER')),
    compliance_status TEXT NOT NULL CHECK (compliance_status IN ('LEGAL', 'CONFLICT', 'UNVERIFIED')),
    ruleset_version   TEXT NOT NULL,
    assignment_status TEXT NOT NULL DEFAULT 'ACTIVE'
                      CHECK (assignment_status IN ('ACTIVE', 'REPLACED', 'CANCELLED')),
    assigned_by       TEXT NOT NULL REFERENCES app_user (user_id),
    assigned_at       TEXT NOT NULL CONSTRAINT crew_assignment_assigned_at_utc CHECK (assigned_at IS strftime('%Y-%m-%dT%H:%M:%SZ', assigned_at) AND length(assigned_at) = 20 AND substr(assigned_at, 12, 2) < '24'),
    version           INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    CHECK (duty_end > duty_start)
);

-- One active pilot per seat per flight, and nobody on the same flight twice.
CREATE UNIQUE INDEX ux_assignment_seat
    ON crew_assignment (flight_id, assigned_role)
    WHERE assignment_status = 'ACTIVE';
CREATE UNIQUE INDEX ux_assignment_crew
    ON crew_assignment (flight_id, crew_id)
    WHERE assignment_status = 'ACTIVE';
CREATE INDEX ix_assignment_crew_time ON crew_assignment (crew_id, duty_start);

-- ---------------------------------------------------------------- events

-- Domain events and the transactional outbox in one table (Assignment 3,
-- sections 4.5.2 and 5.3). A service inserts the event in the same
-- transaction as the business change; published_at stays NULL until the
-- relay has delivered it to every subscriber.
CREATE TABLE operational_event (
    event_id          TEXT PRIMARY KEY,
    event_type        TEXT NOT NULL
                      CHECK (event_type IN ('FlightChanged', 'GateChanged', 'CrewConflict',
                                            'CrewAssignmentChanged', 'RebookingConfirmed',
                                            'NotificationFailed', 'ManualOverride')),
    source_service    TEXT NOT NULL,
    aggregate_type    TEXT NOT NULL,
    aggregate_id      TEXT NOT NULL,
    aggregate_version INTEGER NOT NULL,
    correlation_id    TEXT NOT NULL,
    payload           TEXT NOT NULL DEFAULT '{}',
    occurred_at       TEXT NOT NULL CONSTRAINT operational_event_occurred_at_utc CHECK (occurred_at IS strftime('%Y-%m-%dT%H:%M:%SZ', occurred_at) AND length(occurred_at) = 20 AND substr(occurred_at, 12, 2) < '24'),
    ingested_at       TEXT NOT NULL CONSTRAINT operational_event_ingested_at_utc CHECK (ingested_at IS strftime('%Y-%m-%dT%H:%M:%SZ', ingested_at) AND length(ingested_at) = 20 AND substr(ingested_at, 12, 2) < '24'),
    published_at      TEXT CONSTRAINT operational_event_published_at_utc CHECK (published_at IS strftime('%Y-%m-%dT%H:%M:%SZ', published_at) AND length(published_at) = 20 AND substr(published_at, 12, 2) < '24'),
    -- Per-aggregate ordering: one event of a kind per version of the record.
    UNIQUE (aggregate_type, aggregate_id, aggregate_version, event_type)
);
CREATE INDEX ix_event_outbox ON operational_event (published_at, occurred_at);

CREATE TABLE notification (
    notification_id TEXT PRIMARY KEY,
    passenger_id    TEXT NOT NULL REFERENCES passenger (passenger_id),
    flight_id       TEXT REFERENCES flight (flight_id),
    event_id        TEXT NOT NULL REFERENCES operational_event (event_id),
    channel         TEXT NOT NULL CHECK (channel IN ('PUSH', 'SMS', 'EMAIL')),
    language        TEXT NOT NULL CHECK (language IN ('en', 'es', 'pt', 'ht')),
    message         TEXT NOT NULL,
    delivery_status TEXT NOT NULL CHECK (delivery_status IN ('DELIVERED', 'FAILED')),
    disruption_at   TEXT NOT NULL CONSTRAINT notification_disruption_at_utc CHECK (disruption_at IS strftime('%Y-%m-%dT%H:%M:%SZ', disruption_at) AND length(disruption_at) = 20 AND substr(disruption_at, 12, 2) < '24'),  -- when the disruption was recorded
    created_at      TEXT NOT NULL CONSTRAINT notification_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24'),  -- when this notice was handed to the channel
    read_at         TEXT CONSTRAINT notification_read_at_utc CHECK (read_at IS strftime('%Y-%m-%dT%H:%M:%SZ', read_at) AND length(read_at) = 20 AND substr(read_at, 12, 2) < '24'),
    -- Idempotent consumer: replaying an event cannot notify the same
    -- passenger twice on the same channel.
    UNIQUE (passenger_id, event_id, channel)
);
CREATE INDEX ix_notification_passenger ON notification (passenger_id, created_at);

CREATE TABLE ops_alert (
    alert_id      TEXT PRIMARY KEY,
    alert_type    TEXT NOT NULL CHECK (alert_type IN ('CREW_REST_CONFLICT', 'CREW_GAP', 'REBOOKING_PENDING')),
    target_role   TEXT NOT NULL CHECK (target_role IN ('DISPATCHER', 'CREW_SCHEDULER')),
    flight_id     TEXT REFERENCES flight (flight_id),
    assignment_id TEXT REFERENCES crew_assignment (assignment_id),
    event_id      TEXT REFERENCES operational_event (event_id),
    message       TEXT NOT NULL,
    alert_status  TEXT NOT NULL DEFAULT 'OPEN' CHECK (alert_status IN ('OPEN', 'RESOLVED')),
    created_at    TEXT NOT NULL CONSTRAINT ops_alert_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24'),
    resolved_at   TEXT CONSTRAINT ops_alert_resolved_at_utc CHECK (resolved_at IS strftime('%Y-%m-%dT%H:%M:%SZ', resolved_at) AND length(resolved_at) = 20 AND substr(resolved_at, 12, 2) < '24'),
    resolved_by   TEXT REFERENCES app_user (user_id),
    CHECK ((alert_status = 'RESOLVED') = (resolved_at IS NOT NULL))
);
CREATE INDEX ix_alert_open ON ops_alert (target_role, alert_status, created_at);

-- ----------------------------------------------------------------- audit

-- Append-only: the triggers refuse every UPDATE and DELETE, and refuse an
-- INSERT that names an audit_id already in use, so a record of who did what,
-- when and why cannot be edited, removed or overwritten afterwards.
CREATE TABLE audit_log (
    audit_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id  TEXT REFERENCES app_user (user_id),  -- NULL when the system acted
    actor_label    TEXT NOT NULL,
    action         TEXT NOT NULL,
    entity_type    TEXT NOT NULL,
    entity_id      TEXT,
    outcome        TEXT NOT NULL CHECK (outcome IN ('SUCCESS', 'DENIED', 'FAILED')),
    detail         TEXT NOT NULL DEFAULT '{}',
    correlation_id TEXT,
    created_at     TEXT NOT NULL CONSTRAINT audit_log_created_at_utc CHECK (created_at IS strftime('%Y-%m-%dT%H:%M:%SZ', created_at) AND length(created_at) = 20 AND substr(created_at, 12, 2) < '24')
);

CREATE TRIGGER audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

CREATE TRIGGER audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

-- INSERT OR REPLACE resolves a key conflict by deleting the old row without
-- firing the DELETE trigger, so it has to be stopped before the insert.
CREATE TRIGGER audit_log_no_replace
BEFORE INSERT ON audit_log
WHEN EXISTS (SELECT 1 FROM audit_log WHERE audit_id = NEW.audit_id)
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;
