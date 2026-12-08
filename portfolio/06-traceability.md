# 6. Requirements and architecture traceability

Owner: Mikey · Length: one matrix, one change table, one sentence · Sources: `tests/`, `docs/DESIGN_CHANGES.md`, the merged pull requests

## Implementation traceability matrix

*Fill in every row. "Feature Implemented" is what the user can do. "Architecture Component" is the module (see the README layout) and, in brackets, the Assignment 3 service it stands for. "Test/Evidence" is the name of an automated test in `tests/` or a screenshot in section 5. "Status" is exactly one of: Implemented, Partially Implemented, Not Implemented. Two rows are filled in as examples. Add rows for anything else that gets built, and keep a few honest "Not Implemented" rows.*

| Requirement ID | Requirement | Feature Implemented | Architecture Component | Test/Evidence | Status |
|---|---|---|---|---|---|
| FR-SCH-01 | One real-time dashboard of aircraft, crew and gate for every flight | Operations dashboard lists each flight with gate, status, aircraft, captain and first officer with compliance status, and load | `app/dispatch.py` (Flight/Gate Service read model) | `test_each_role_signs_in_and_lands_on_its_own_workspace`; stage 2 screenshot | Implemented |
| NFR-SEC-03 | Protect passenger, payment and crew data from unauthorised access | Sign-in, role checks on every page, passengers limited to their own bookings, refusals audited | `app/auth.py`, `app/security.py` (API gateway and identity) | `test_each_role_is_refused_the_other_roles_pages`; `test_another_passengers_booking_looks_like_it_does_not_exist` | Implemented |
| FR-PAX-01 | | | | | |
| FR-PAX-02 | | | | | |
| FR-PAX-03 | | | | | |
| FR-PAX-04 | | | | | |
| FR-PAX-05 | | | | | |
| FR-SCH-05 | | | | | |
| FR-CREW-01 | | | | | |
| FR-CREW-02 | | | | | |
| FR-CREW-03 | | | | | |
| FR-DIS-02 | | | | | |
| FR-INT-01 | | | | | |
| FR-RPT-04 | | | | | |
| NFR-PERF-01 | | | | | |
| NFR-COMP-01 | | | | | |
| NFR-INT-01 | | | | | |
| NFR-REL-01 | | | | | |

## What changed from the Assignment 3 design

*Copy the table from `docs/DESIGN_CHANGES.md` here once stage 5 is merged (Original Design → Problem Encountered → Change Made → Reason).*

## Architecture Decision Log update

*One or two sentences: no architectural decision was reversed. AD-04 gets a prototype note: SQLite stands in for PostgreSQL with the same relational schema, constraints and ACID transactions.*
