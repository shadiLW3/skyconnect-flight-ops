# 5. Working application

Owners: each stage owner adds their own stage · Length: two or three screenshots and two sentences per stage

*Under your stage's heading, add your screenshots and two sentences: what the screen shows and which requirement it meets.*

All screenshots are of the final interface, taken from the running app on a freshly seeded database.

## Stage 1: flight status board (Shadi)

![Public flight status board listing eight flights](images/stage1-flight-board.png)

The public board reads every flight's times, gate, status and remaining seats from the database. It is the read side of FR-PAX-01 (live flight status) and shows database retrieval working end to end.

## Stage 2: sign-in and the three role workspaces (Shadi)

![Sign-in page refusing a wrong password](images/stage2-sign-in-refused.png)

A wrong password is refused with one generic message, the same one an unknown email gets, so the page never reveals whether an account exists (NFR-SEC-03). Five in a row lock the account for 5 minutes.

![Dispatcher's operations dashboard](images/stage2-dispatcher-dashboard.png)

The dispatcher's workspace puts each flight's gate, status, aircraft, crew with rest-compliance status, and load in one view (FR-SCH-01).

![Passenger's My trips page](images/stage2-passenger-my-trips.png)

A passenger sees only their own bookings (FR-PAX-01, NFR-SEC-03).

![Access denied page shown to a passenger who opened the dispatcher's address](images/stage2-access-denied.png)

The same passenger typing the dispatcher's address is refused, and the attempt is written to the audit log (NFR-SEC-03).

## Stage 3: delay, notification and self-service rebooking (Tarek)

Dispatch records a 90-minute weather delay for SC101 and processes 58 simulated notifications (FR-SCH-01, FR-PAX-02, NFR-PERF-01). Lucia sees the reason in Spanish and receives a confirmation and boarding pass after moving to SC103 (FR-PAX-03, FR-PAX-04).

![Dispatcher recorded the SC101 delay](images/stage3-dispatch-delay.png)

![Lucia’s Spanish disruption notification](images/stage3-spanish-notification.png)

![SC103 rebooking confirmation and boarding pass](images/stage3-confirmation.png)

## Stage 4: crew rest conflict and replacement (Mikey)

After dispatch delays SC101 by 90 minutes, the scheduler sees Elena Marlowe’s SC402 conflict showing 9 hours of rest against 10 required and can review Tomas Ibarra as the only eligible replacement, with reasons for excluding Priya, Marcus, and Hannah (FR-CREW-01, FR-CREW-02). Confirming Tomas resolves the conflict, marks Elena’s old assignment as replaced, and updates the SC402 captain in Operations (partial FR-CREW-03 coverage).

![Crew scheduler flags Elena Marlowe’s SC402 assignment with 9 hours of rest against 10 required](images/stage4-scheduler-conflict.png)

![SC402 review offers Tomas Ibarra and explains why Priya Nand, Marcus Oyelaran, and Hannah Lindqvist are ineligible](images/stage4-replacement-review.png)

![Operations confirms Tomas Ibarra as the current SC402 captain with Legal status](images/stage4-dispatcher-replacement.png)

## Stage 5: validation, refusals and error pages (Tijanni)

![Operations dashboard showing two specific validation messages after a delay of 0 minutes with no reason was submitted](images/stage5-validation-messages.png)

A delay of 0 minutes with no reason, sent with the browser's own checks switched off, is refused by the server with one message per problem and SC101 stays On Time (FR-SCH-01, input validation). The refusal is written to the audit log.

![Lucia's booking showing a pending rebooking to SC103 while the reservation system is unavailable](images/stage5-rebooking-pending.png)

With the reservation system unavailable, Lucia's request is recorded as pending and her original SC101 booking stays on file; pressing the button again resolves the same request instead of creating a second one (FR-PAX-03, FR-INT-01).

![Friendly error page saying nothing was changed, shown when the database refused a write during a rebooking](images/stage5-friendly-error.png)

When the database refuses a write half-way through a rebooking, the whole transaction is rolled back and the passenger sees this page instead of a stack trace. Afterwards his booking was still on SC101 and the seat counts were unchanged at 58 and 41.

## How to run it

See the README: four commands, then <http://127.0.0.1:8000>.
