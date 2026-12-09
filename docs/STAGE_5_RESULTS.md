# Stage 5 verification

Command: `python -m pytest -q`. Result: **327 passed in 45.75s** on Python 3.13.18, and 327 passed on Python 3.9.25, at commit `61fd566`. That is the 122 tests from stages 1 to 4, unchanged, plus 148 from the stage 1 and 2 reviews and 57 for stage 5.

| Acceptance requirement in the [brief](STAGE_5_BRIEF.md) | What was built or confirmed | Test | Outcome |
|---|---|---|---|
| Every form validated on the server with specific messages; data unchanged on rejection | `app/validation.py`; a check and message per field on the delay form; the rebooking and replacement forms accept exactly one well-formed id and recheck it against the real options inside the transaction | T04 (33 refusals, 3 accepted limits) | Pass |
| Role and ownership checks on every protected GET and POST; refusals audited without secrets | Already in place from stages 2 to 4. Stage 5 added audit records for refused or altered submissions (`FLIGHT_CHANGE_REFUSED`, `REBOOKING_REFUSED`). The stage 2 review added default deny at run time | T06, plus the access matrix in `tests/test_auth_spec.py` | Pass |
| Generic login refusal; lock after five failures; documented unlock policy | Already in place. The lock ends by itself after 5 minutes; `python manage.py reset-db` clears it on a demo machine (README) | T01, T02 | Pass |
| Reservation outage: booking and seats preserved, pending recorded, retries do not duplicate | Confirmed from stage 3 | T07 | Pass |
| Notification failure: flight change kept, failed delivery recorded, status accurate | Confirmed from stage 3, with each fallback step measured | T09 | Pass |
| Database error: rollback, friendly page, no stack trace, detail logged, no false success | Confirmed for a failure at five different writes in a rebooking and in the middle of a delay | T05, T09 | Pass |
| Rebooking atomic across booking, both seat counts and the rebooking record | Confirmed | T05 | Pass |
| The eight acceptance checks automated, with measured notification time, plus one more non-functional test | `tests/test_acceptance.py`; 58 of 58 passengers notified in 0.006 s | T01 to T09 | Pass |
| Stage 4 behaviour preserved (rest boundaries, single legal replacement, consent, correlated events) | No stage 3 or stage 4 test was changed; all 55 still pass | `test_rebooking.py`, `test_crew_rest.py`, `test_crew_replacement.py` | Pass |

Full expected and actual results for T01 to T09 are in [portfolio section 8](../portfolio/08-testing.md). Screenshots in portfolio section 5 were taken from the running app on a freshly seeded database.

## Limits

- **Audit storage outage.** An audit record is written in the same transaction as the change it describes. If the audit table cannot be written, the change is rolled back and the user sees the "nothing was changed" page. The system refuses to act unrecorded; it does not queue audit records for later. A refusal that could not be recorded is still refused, and the failure goes to the server log.
- **Simulated delivery and reservations.** Notification delivery and the reservation system are local stand-ins. T08's time is the application's own work, not a provider's latency.
- **Injected failures.** Database failures are produced by triggers that refuse one specific write. Disk-full and lock-timeout conditions were not reproduced separately; they raise the same kind of error and take the same path.
- **Not claimed.** Full FAA Part 117 compliance and individual notification of a replacement pilot remain outside the prototype, as recorded in `docs/DESIGN_CHANGES.md`.
