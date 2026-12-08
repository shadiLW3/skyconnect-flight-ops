# 5. Working application

Owners: each stage owner adds their own stage · Length: two or three screenshots and two sentences per stage

*Under your stage's heading, add your screenshots and two sentences: what the screen shows and which requirement it meets.*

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

## Stage 4: crew rest conflict and replacement (Mikey)

## Stage 5: validation, refusals and error pages (Tijanni)

## How to run it

See the README: four commands, then <http://127.0.0.1:8000>.
