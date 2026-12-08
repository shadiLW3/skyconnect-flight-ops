# 4. Final architecture and database design

Owner: Tarek · Length: one page plus two diagrams · Sources: Assignment 3 Figures 3 and 5, `docs/DESIGN_CHANGES.md`, `app/schema.sql`, the "Layout" section of the README

## Architecture as built

*Redraw Assignment 3 Figure 5 for the prototype and insert it here. It should show: browser → one Flask application (identity layer: `auth.py`, `security.py`; domain modules: `board`, `passenger`, `dispatch`, `crew`, and the modules added in stages 3-4) → SQLite database, with the event/outbox table and the reservation-system stand-in. Save the editable file in `portfolio/diagrams/`.*

*Then three or four sentences: which Assignment 3 styles are kept (layered client/server, one module per domain service, events through a transactional outbox, an adapter in front of the reservation system) and that the differences are listed in section 6.*

## Database as built

*Redraw Assignment 3 Figure 3 from `app/schema.sql` and insert it here. Tables: passenger, crew_member, app_user, user_session, flight, ext_seat_inventory, booking_reference, rebooking, crew_assignment, operational_event, notification, ops_alert, audit_log. Save the editable file in `portfolio/diagrams/`.*

*Then three or four sentences on the rules the database itself enforces: a flight cannot be oversold, a rebooking cannot be marked confirmed without a reservation-system confirmation, the audit log cannot be edited or deleted, and every timestamp is stored in one UTC format.*
