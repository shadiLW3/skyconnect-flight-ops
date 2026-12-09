# Stage 4 verification

Command `python -m pytest -q`. Result on 8 December 2026 **122 passed in 14.27 seconds**, including all 73 original tests and 49 Stage 4 tests. The Phase 4 baseline was 121 passed. Phase 4 added one regression test for the scheduler summary and the report-time cutoff on its review link.

Browser acceptance used Google Chrome 158 through Playwright against the running Flask application. The workflow and coverage-gap cases each used a separate temporary SQLite database initialized from the synthetic seed. Dispatcher, scheduler, and passenger sign-ins used separate browser contexts. Browser checks used rendered pages and submitted forms. Assignment history, exact rest durations, events, and audit records were checked directly in the same databases. The workspace database was left in place.

| Team acceptance check | Observed result | Outcome |
|---|---|---|
| Delay SC101 by 20 minutes | The scheduler showed no open conflicts. SQLite duty times gave Elena 10 hours 10 minutes before SC402. | Pass · Chrome + SQLite |
| Revise the delay to 30 minutes | The scheduler still showed no open conflicts. SQLite duty times gave Elena exactly 10 hours of rest. | Pass · Chrome + SQLite |
| Revise the delay to 90 minutes | Elena’s SC402 captain assignment displayed `Conflict`. The scheduler summary showed 9 hours actual and 10 hours required. | Pass · Chrome + SQLite |
| Review the conflict | The roster showed the pilot, seat, route, and open status. **Review replacements** opened the SC402 review. | Pass · Chrome |
| Identify the only eligible pilot | Tomas Ibarra was the only selectable pilot. | Pass · Chrome |
| Explain the three required refusals | Priya had 4 hours of rest after SC212, Marcus lacked the E175 rating, and Hannah was on leave. The page displayed the reasons without selection controls. | Pass · Chrome |
| Confirm as the crew scheduler | Selecting Tomas displayed the reassignment confirmation and returned to the roster. | Pass · Chrome |
| Preserve the original assignment | Elena’s original SC402 assignment had status `REPLACED`. | Pass · SQLite after Chrome submission |
| Save the replacement | Tomas’s SC402 captain assignment was `ACTIVE` and `LEGAL`. The roster displayed him as `Legal`. | Pass · Chrome + SQLite |
| Resolve the scheduler conflict | The scheduler showed no open conflicts, and SQLite confirmed that the conflict closed. | Pass · Chrome + SQLite |
| Show the updated captain to dispatch | The SC402 row displayed Capt. Tomas Ibarra with a `Legal` label. | Pass · Chrome |
| Refuse unauthorized and manipulated confirmation | A dispatcher’s browser POST returned `403`. Changing the scheduler’s form choice to Priya produced a refusal and preserved Elena’s active assignment until the authorized confirmation. | Pass · Chrome + SQLite |
| Escalate without an eligible pilot | With Tomas on leave in the separate synthetic fixture, the review had no confirm button. Elena remained assigned, the conflict stayed open, and one gap appeared in Operations. Cancelling Priya’s SC212 duty cleared the gap and made her selectable. Cancelling SC402 then closed the scheduler conflict. | Pass · Chrome + SQLite |
| Check events and audit records | `CrewConflict` and `FlightChanged` shared a correlation ID. `CrewAssignmentChanged` and the reassignment audit recorded the scheduler, time, reason, and both assignment IDs. Both refusals were audited. | Pass · SQLite after Chrome submissions |
| Preserve passenger recovery | Lucia saw the Spanish weather notice, rebooked from SC101 to SC103, and received a boarding pass. Dispatch showed SC101 at 57 / 76 and SC103 at 42 / 76. | Pass · Chrome |

The roster and review fitted a 390-pixel Chrome viewport without page-level horizontal overflow. The full automated suite also checks scheduled duty ordering, overlaps, current estimates, stale reviews, duplicate submissions, the duty-report cutoff, CSRF, cancellation, and transaction rollback. No additional manual verification is outstanding for the listed checks. A team demo rehearsal and final portfolio assembly are still pending.

## Browser evidence for portfolio section 5

- The crew scheduler’s summary shows Elena’s SC402 conflict and the 9-hour versus 10-hour comparison. [Scheduler screenshot](../portfolio/images/stage4-scheduler-conflict.png)
- The review shows Tomas as the only selectable candidate and gives read-only reasons for Priya, Marcus, Hannah, and the other pilots. [Replacement review screenshot](../portfolio/images/stage4-replacement-review.png)
- The Operations dashboard shows Tomas as SC402 captain after reassignment. [Dispatcher screenshot](../portfolio/images/stage4-dispatcher-replacement.png)

## Prototype limitations

`P117-PROTO-0.1` applies a simplified 10-hour rest rule to estimated duty times in scheduled order. Its FAA Part 117 coverage is partial. The synthetic cancellation model removes the whole planned duty. Confirmation closes at the report time calculated from the current estimates, so the demo needs a freshly seeded schedule. Individual replacement-pilot notification under FR-CREW-03 is partial because the current notification delivery path targets passengers and the staff alert path targets roles. [Design changes](DESIGN_CHANGES.md#stage-4-prototype-behavior)

## Phase 5 traceability recheck

An isolated Flask test-client check set the stored rebooking consent flag to off for the synthetic Lucia booking after a delay. The booking page hid the rebooking offer, and a direct confirmation request with her valid session and CSRF token was refused. The booking stayed on SC101 and SQLite contained no rebooking record for it. This verifies use of the stored flag under FR-PAX-05 and is separate from the Phase 4 Chrome run.

The full Phase 5 rerun on 8 December 2026 reported **122 passed in 14.55 seconds** with `python -m pytest -q`. All three Stage 4 screenshots in section 5 loaded in a Chrome preview rendered from the portfolio Markdown. Git whitespace checks passed.
