# 8. Testing
Stage 4 baseline: 122 passed in 14.55 seconds on 8 December 2026. Stage 5 results pending execution. Run `python -m pytest -q` from repository root using its configured environment.

| ID | Test / setup | Expected | Actual | Pass/Fail |
|---|---|---|---|---|
| T01 | Sign in separately as dispatcher, scheduler, passenger | Each reaches authorized landing page | Not run | Pending |
| T02 | Wrong password five consecutive times, then correct password | Generic refusal; fifth failure locks account; correct password cannot bypass lock | Not run | Pending |
| T03 | Fresh seed: delay SC101 90 minutes, Weather; Lucia opens Spanish notice, rebooks SC103 | Notice, successful rebooking and boarding pass; SC101 57/76, SC103 42/76 | Not run | Pending |
| T04 | Submit -10, 0, 1441, letters, blank reason and altered IDs separately | Friendly refusal; no business changes, no success event | Not run | Pending |
| T05 | Rebook successfully; repeat on fresh fixture with injected failure after first write | Booking, both seat counts and rebooking record commit together; failure rolls all back | Not run | Pending |
| T06 | Passenger GET/POST /ops, /crew and another passenger booking; alter confirmation IDs | Refusal and audit for each; no unauthorized changes or disclosure | Not run | Pending |
| T07 | Set RESERVATION_MODE to supported unavailable value and attempt rebooking | Pending status and friendly message; original booking and seat counts unchanged | Not run | Pending |
| T08 | Fresh seed, 58 SC101 passengers; time delay-to-notification completion with monotonic clock | 58 distinct affected passengers notified in under 90 seconds; record elapsed time and channel scope | Not run | Pending |
| T09 | Inject database/notification failures and inspect responses | No stack traces or secrets; known state, accurate status and rollback where applicable | Not run | Pending |

## Additional regression coverage
Check CSRF, stale crew review, duplicate submission, 10-hour rest boundary, coverage gaps, cancellation, stored consent and correlated audit/events. For T08 verify completed notification records for all 58 distinct passengers, not merely queued work or HTTP response time; describe synthetic delivery limitations. Record environment, commit SHA, test command, measured time and screenshots after execution.
