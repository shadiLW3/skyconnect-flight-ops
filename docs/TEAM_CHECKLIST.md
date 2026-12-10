# Team checklist

What each person does for the final assignment. Tick a box by changing `[ ]` to `[x]`.

**Nobody has to write code by hand.** The brief wants development done through prompts. Each stage is generated from a short written brief and lands on a branch. On your stage you write the brief, test what comes back, report what is wrong and merge it. Your portfolio parts are documents.

| Person | Build stage (branch) | Portfolio files |
|---|---|---|
| Shadi | 1 Foundation, 2 Sign-in and roles | `07`, `15`, final assembly |
| Tarek | 3 Passenger rebooking (`stage-3-rebooking`) | `01`, `02`, `03`, `04`, `13` |
| Mikey | 4 Crew rest conflict (`stage-4-crew-rest`) | `06`, `10`, `11-sprint-plan` |
| Tijanni | 5 Hardening and tests (`stage-5-hardening`) | `08`, `09`, `11-timeline`, `12` |

Stages are built in order; each builds on the one before.

## Everyone

- [x] ~~Accept the GitHub invite, clone the repo, follow the README, and confirm the app runs and `python -m pytest -q` passes~~ Not needed: there is no demo
- [x] ~~Read `docs/DESIGN_CHANGES.md` (where the prototype differs from Assignment 3 and why)~~ Not needed: there is no demo
- [x] Two or three lines of your own in `portfolio/14-lessons-learned.md`
- [x] ~~One team demo rehearsal. Anyone can be asked about any of the eight demo items: login, two roles, one complete workflow, database interaction, authorization, error handling, requirement traceability, one AI problem and its correction~~ Not needed: there is no demo
- [x] ~~Demo split agreed. Suggested: Shadi login and the two roles; Tarek the complete workflow and database interaction; Mikey requirement traceability and the crew-rest conflict; Tijanni authorization, error handling, and one AI problem and its correction~~ Not needed: there is no demo
- [ ] Your individual peer evaluation (submitted separately; required)

## Your build stage

1. **Brief.** Write five to eight sentences on what your stage must do, covering the points under your name, and send it to Shadi. Screenshot it for the prompt log. The result is pushed to your branch. (Or build it yourself with your own AI tool on that branch.)
2. **Test.** Check out the branch, run `python manage.py reset-db`, then run the tests and the app. Work through the checks under your name and note pass or fail for each. Then try to break it.
3. **Report.** Add anything wrong to `docs/AI_ISSUES.md` in the same four-part shape as the existing entries. Shadi gets it fixed on the same branch; recheck.
4. **Merge.** Open a pull request into `main` with your check results in the description, and merge it. Add two or three screenshots under your stage in `portfolio/05-working-application.md`.

## Your portfolio parts

Each file in `portfolio/` already has the headings and tables the brief requires, with a note on what goes in and where the material comes from. Fill it in and commit. Summarise Assignments 1-3; do not paste them.

---

## Shadi Latif

- [x] Stage 1 Foundation: project, database, synthetic data, flight status board
- [x] Stage 2 Sign-in and roles. Each check is an automated test in `tests/test_auth.py`:
  - [x] Each role signs in and lands on its own page
  - [x] A wrong password and an unknown email get the same message
  - [x] Five wrong passwords lock the account for 5 minutes
  - [x] A passenger is refused `/ops` and `/crew`, and the attempt is audited
  - [x] A passenger cannot open another passenger's booking
  - [x] A saved copy of the session cookie stops working after sign-out
- [x] Run each later stage's brief when its owner sends it, and pass back fixes
- [x] `07-ai-development-process.md`: prompt table filled in; five screenshots added (stage 1 prompt and reply, stage 2 reply, Mikey's, Tijanni's)
- [x] `15-ai-declaration.md`: filled in through stage 5
- [x] Run instructions confirmed from a fresh copy of the repo
- [ ] Final assembly: one portfolio PDF, source code, editable diagrams, backlog, timeline, budget; submit; backup in Teams

## Tarek Eltantawy

Stage 3, passenger rebooking (`stage-3-rebooking`). From your Assignment 2 use cases "Receive Disruption Notification" and "Self-Service Rebook".

- [x] Brief. It must cover:
  - A dispatcher marks a flight delayed (new time, reason) or cancelled
  - Every passenger on it is notified in their own language, with the cause, within 90 seconds; push first, SMS or email as backup; a failed delivery is recorded and the passenger is not marked as notified
  - The passenger sees alternatives with live seat counts, picks one and confirms
  - The seat is rechecked on confirming; the booking is confirmed only when the reservation system confirms it; a boarding pass is issued
  - What happens when the seat has just gone, and when the reservation system is down or gives no clear answer (pending, never double-booked)
- [x] Checks:
  - [x] Dispatcher delays SC101 by 90 minutes, reason "Weather": it shows "Delayed" with the new time on the dashboard and the public board
  - [x] `lucia.ferrer@example.com` has a notice about SC101 in Spanish with the reason, created under 90 seconds after the delay
  - [x] Her options are SC103 (35 seats) and SC105 (1 seat); SC107 is full and cannot be chosen
  - [x] She confirms SC103: confirmation and boarding pass shown, "My trips" shows SC103, the dashboard shows SC101 at 57 / 76 and SC103 at 42 / 76
  - [x] `avery.collins@example.com` takes the last seat on SC105; `rafael.moura@example.com` then tries SC105, is told it is gone, gets fresh options, and his booking is unchanged
  - [x] With the reservation system set to unavailable, a rebooking shows "pending", never "confirmed"
  - [x] `jordan.blake@example.com` (SC210, not delayed) gets no notice and no rebooking offer
- [x] Screenshots added to section 5 and [acceptance checks recorded](STAGE_3_RESULTS.md)
- [x] Pull request opened and merged
- [x] ~~Screenshot of your stage prompt and its result, added under Screenshots in `07-ai-development-process.md`~~ Not needed: section 7 already has the brief's maximum of five
- [x] `01-executive-summary.md`
- [x] `02-skyconnect-problem.md`
- [x] `03-key-requirements.md`
- [x] `04-architecture-and-database.md`, with the editable diagram files in `portfolio/diagrams/`
- [x] Sequence diagram of the rebooking workflow as built, revised from your Assignment 2 diagram, added to `04-architecture-and-database.md` with its editable file in `portfolio/diagrams/`
- [x] `13-feedback-and-improvements.md`

## Mikey Ulleweit

Stage 4, crew rest conflict (`stage-4-crew-rest`). From your Assignment 2 use case "Detect and Resolve Crew Coverage Gap".

- [x] [Brief](STAGE_4_BRIEF.md). It must cover:
  - A delay moves the pilots' duty periods, and rest is rechecked before each of their next duties
  - The rule: at least 10 hours between release from one duty and reporting for the next (prototype ruleset `P117-PROTO-0.1`, a simplified FAA Part 117)
  - A conflict flags the assignment and alerts the crew scheduler
  - The scheduler sees only legal replacements (rated, available, rested), picks one and confirms; the choice is rechecked at that moment
  - The old assignment is marked replaced; an event and an audit record say who, when and why
  - No legal replacement: the gap stays open and goes to dispatch. An illegal assignment can never be saved
- [x] [Checks](STAGE_4_RESULTS.md):
  - [x] Dispatcher delays SC101 by 20 minutes: no crew alert (the captain still has over 10 hours before SC402)
  - [x] Delay of 90 minutes instead: `crew@skyconnect.test` sees an alert that Capt. Elena Marlowe's SC402 assignment has 9 hours of rest and needs 10; the roster shows it as "Conflict"
  - [x] Replacements for SC402 captain offer Tomas Ibarra, and exclude Priya Nand (too little rest after SC212), Marcus Oyelaran (not rated on the E175) and Hannah Lindqvist (on leave), each with the reason
  - [x] Assigning Tomas Ibarra: SC402 shows him as captain and "Legal", the alert is resolved, the old assignment is marked replaced
  - [x] Forcing an illegal choice by editing the form in the browser's developer tools is refused
  - [x] The dispatcher's dashboard shows the new SC402 captain
- [x] Problems logged and three application screenshots added to section 5
- [x] Pull request opened and merged after approval
- [x] Screenshot of your stage prompt and its result, added under Screenshots in `07-ai-development-process.md`
- [x] `06-traceability.md` (matrix, design changes, Architecture Decision Log note for Stage 4)
- [x] `10-product-backlog.md` (12-15 items for delivering the full system)
- [x] `11-sprint-plan.md` (3-week sprints)
- [x] Mikey’s contribution to `14-lessons-learned.md`
- [x] Refresh applicable traceability evidence after Stage 5 is merged

## Tijanni Clarke

Stage 5, hardening and tests (`stage-5-hardening`).

- [x] [Brief](STAGE_5_BRIEF.md). It must cover:
  - Every form checks its input on the server and says what is wrong (a delay of zero, negative or over a day; a missing reason; an altered flight, booking or pilot id)
  - Every page checks the user's role and that the record is theirs; every refusal is audited
  - Every failure ends in a known state with a plain message (reservation system unavailable, notification not delivered, database error); no stack traces
  - The brief's eight tests as automated tests, plus one non-functional test
- [x] [Checks](STAGE_5_RESULTS.md). These are the brief's eight tests. Record Expected, Actual and Pass/Fail for each; they go straight into `08-testing.md`:
  - [x] 1 Successful login: each role reaches its own page
  - [x] 2 Invalid login: a wrong password gets a generic refusal; five in a row lock the account
  - [x] 3 Main workflow: delay, notice, rebook, confirmation
  - [x] 4 Invalid input: a delay of -10, a blank reason, and letters in the minutes box are each refused and nothing is saved
  - [x] 5 Database transaction: a rebooking changes the booking, both seat counts and the rebooking record together; a failed one changes none of them
  - [x] 6 Authorization: a passenger is refused `/ops`, `/crew` and another passenger's booking
  - [x] 7 Failure condition: reservation system unavailable gives "pending" and a friendly message
  - [x] 8 Non-functional (NFR-PERF-01): all 58 passengers on SC101 are notified in under 90 seconds; record the measured time
- [x] Problems logged, branch merged into `main`, screenshots added
- [x] Screenshot of your stage prompt and its result, added under Screenshots in `07-ai-development-process.md`
- [x] `08-testing.md`
- [x] `09-ai-problems.md` (at least three, from `docs/AI_ISSUES.md`)
- [x] `11-timeline.md` (uses Mikey's sprint plan)
- [x] `12-staffing-and-budget.md` ($100 an hour, plus 30% overhead)
