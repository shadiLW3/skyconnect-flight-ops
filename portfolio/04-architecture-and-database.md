# 4. Final architecture and database design

## Architecture as built

```mermaid
flowchart TB
    Browser["Browser · public board and role workspaces"]
    Browser --> Identity
    subgraph Flask["Single Flask application"]
        Identity["Routing, identity and security · auth.py / security.py"]
        Identity --> Board["Board"]
        Identity --> Passenger["Passenger portal"]
        Identity --> Dispatch["Dispatch"]
        Identity --> Crew["Crew roster"]
        Passenger --> Rebooking["Rebooking orchestrator"]
        Rebooking --> Adapter["Reservation adapter"]
        Dispatch --> Disruption["Disruption service"]
        Disruption --> Delivery["Simulated push / SMS / email"]
    end
    subgraph SQL["SQLite"]
        Data["Flights, bookings, crew, sessions and audit"]
        Events["Operational events and transactional outbox"]
        Notices["Notification delivery records"]
        Inventory["Reservation-system stand-in · ext_seat_inventory"]
    end
    Board --> Data
    Crew --> Data
    Passenger --> Data
    Passenger --> Notices
    Disruption --> Data
    Disruption --> Events
    Delivery --> Notices
    Rebooking --> Data
    Rebooking --> Events
    Adapter --> Inventory
```

[Editable architecture diagram](diagrams/prototype-architecture.mmd)

The browser presents the public board and the three role workspaces. One Flask application handles identity, session and role checks, then routes to the board, passenger, dispatch or crew module. Dispatch records flight changes in a transactional outbox and hands notification delivery to an in-process subscriber, while the reservation adapter mediates rebooking inventory and confirmations. Section 6 records the infrastructure substitutions from Assignment 3.

## Database as built

```mermaid
erDiagram
    PASSENGER o|--o| APP_USER : "optional passenger account"
    APP_USER ||--o{ USER_SESSION : opens
    APP_USER ||--o{ REBOOKING : requests
    APP_USER ||--o{ CREW_ASSIGNMENT : assigns
    APP_USER o|--o{ AUDIT_LOG : acts
    APP_USER o|--o{ OPS_ALERT : resolves
    PASSENGER ||--o{ BOOKING_REFERENCE : holds
    PASSENGER ||--o{ NOTIFICATION : receives
    FLIGHT ||--o| EXT_SEAT_INVENTORY : has
    FLIGHT ||--o{ BOOKING_REFERENCE : carries
    FLIGHT ||--o{ REBOOKING : "origin flight"
    FLIGHT ||--o{ REBOOKING : "replacement flight"
    FLIGHT ||--o{ CREW_ASSIGNMENT : staffs
    FLIGHT o|--o{ NOTIFICATION : concerns
    FLIGHT o|--o{ OPS_ALERT : concerns
    CREW_MEMBER ||--o{ CREW_ASSIGNMENT : serves
    CREW_ASSIGNMENT o|--o{ OPS_ALERT : flags
    BOOKING_REFERENCE ||--o{ REBOOKING : changes
    OPERATIONAL_EVENT ||--o{ NOTIFICATION : triggers
    OPERATIONAL_EVENT o|--o{ OPS_ALERT : triggers

    PASSENGER {
        text passenger_id PK
        text language_preference
        integer consent_rebooking
    }
    APP_USER {
        text user_id PK
        text passenger_id FK, UK
        text role
    }
    USER_SESSION {
        text session_key_hash PK
        text user_id FK
        text ended_at
    }
    FLIGHT {
        text flight_id PK
        text flight_number
        text estimated_departure
        text flight_status
    }
    EXT_SEAT_INVENTORY {
        text flight_id PK, FK
        integer seats_sold
        integer seats_total
    }
    BOOKING_REFERENCE {
        text booking_id PK
        text passenger_id FK
        text flight_id FK
        text booking_status
    }
    REBOOKING {
        text rebooking_id PK
        text booking_id FK
        text from_flight_id FK
        text to_flight_id FK
        text requested_by FK
        text idempotency_key UK
        text external_confirmation
    }
    CREW_MEMBER {
        text crew_id PK
        text qualification
    }
    CREW_ASSIGNMENT {
        text assignment_id PK
        text flight_id FK
        text crew_id FK
        text assigned_by FK
        text compliance_status
    }
    OPERATIONAL_EVENT {
        text event_id PK
        text aggregate_id
        text event_type
        text published_at
    }
    NOTIFICATION {
        text notification_id PK
        text passenger_id FK
        text flight_id FK
        text event_id FK
        text delivery_status
    }
    OPS_ALERT {
        text alert_id PK
        text flight_id FK
        text assignment_id FK
        text event_id FK
        text resolved_by FK
    }
    AUDIT_LOG {
        integer audit_id PK
        text actor_user_id FK
        text correlation_id
        text action
    }
```

[Editable database diagram](diagrams/prototype-database.mmd)

SQLite prevents seat inventory from exceeding capacity and requires an external reservation confirmation reference before a rebooking row can be marked confirmed. The booking transfer, inventory updates and confirmation commit together. Database triggers keep audit entries append-only. The application stores timestamps in one UTC text format, and a database check on every timestamp column refuses anything else.

## Rebooking sequence as built

```mermaid
sequenceDiagram
    autonumber
    actor P as Passenger
    participant W as Passenger portal<br/>passenger.py
    participant R as Rebooking orchestrator<br/>rebooking.py
    participant A as Reservation adapter<br/>reservation.py
    participant D as SQLite<br/>bookings, seat inventory,<br/>events, audit

    P->>W: Open the disrupted booking
    W->>D: Check session, role and ownership
    W->>A: alternatives(booking)
    A->>D: Flights on the route with seats left
    A-->>W: Options with live seat counts
    W-->>P: Choices (a full flight is not offered)
    P->>W: Choose a flight and confirm, with the anti-forgery token
    W->>D: BEGIN IMMEDIATE, then re-read the booking under the lock
    W->>R: confirm(booking, chosen flight)
    R->>D: Recheck disrupted status and consent, record the attempt with its idempotency key
    R->>A: transfer(booking, attempt)
    alt Reservation confirmed
        A->>D: Seat count +1 on the new flight, -1 on the old
        A-->>R: Confirmation reference
        R->>D: Attempt CONFIRMED, booking moved, boarding pass, event and audit record
        W->>D: COMMIT
        W-->>P: Confirmed itinerary and boarding pass
    else Seat gone since the page was loaded
        A-->>R: Refused, nothing written
        R->>D: Attempt FAILED, audit record
        W->>D: COMMIT
        W-->>P: "No longer available" and fresh choices, booking unchanged
    else Reservation system unavailable or unclear
        A-->>R: No definite answer
        R->>D: Attempt stays PENDING with its cause, audit record
        W->>D: COMMIT
        W-->>P: "Rebooking pending", a retry resolves the same attempt
    else Database error at any write
        W->>D: ROLLBACK
        W-->>P: "Nothing was changed"
    end
```

[Editable sequence diagram](diagrams/rebooking-sequence.mmd)

This revises Assignment 2, Figure 6 (Self-Service Rebook) to show what the prototype does. Three things changed:

- **Lifelines.** The Inventory service and Sabre / Amadeus became one reservation adapter over a local seat-inventory table. The Passenger app is the web portal. Boarding pass / benefits is no longer a separate lifeline: the pass is written with the booking, and benefits are not built.
- **One transaction.** Steps 8 to 15 run inside a single database transaction, so the booking, both seat counts, the rebooking record, the event and the audit record commit together or not at all. Figure 6's "reconcile before retry" became a pending attempt with an idempotency key, which a retry resolves instead of duplicating.
- **Two branches added.** A choice that is not a real option on the route is refused and audited before any attempt is recorded, and a database error at any write rolls everything back.
