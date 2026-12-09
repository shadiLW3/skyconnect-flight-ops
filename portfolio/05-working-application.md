# 5. Working application

Owners: each stage owner adds their own stage · Length: two or three screenshots and two sentences per stage

*Under your stage's heading, add your screenshots and two sentences: what the screen shows and which requirement it meets.*

## Stage 1: flight status board (Shadi)

## Stage 2: sign-in and the three role workspaces (Shadi)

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

## How to run it

See the README: four commands, then <http://127.0.0.1:8000>.
