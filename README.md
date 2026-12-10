# SkyConnect Smart Flight Operations: prototype

ECE 412 / CSC 431 final group assignment, Team Rocket (Tijanni Clarke, Tarek Eltantawy, Shadi Latif, Mikey Ulleweit).

A local, working prototype of the system designed in Assignments 1-3. All data is synthetic.

**Final portfolio:** [`portfolio/SkyConnect_Team_Rocket_Final_Portfolio.pdf`](portfolio/SkyConnect_Team_Rocket_Final_Portfolio.pdf), all 15 sections in one PDF.

**Teammates: start with [`docs/TEAM_CHECKLIST.md`](docs/TEAM_CHECKLIST.md).** It lists exactly what each person does, step by step.

## Run it

Needs Python 3.9 or newer. Nothing else to install: the database is a SQLite file created on first run.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Then open <http://127.0.0.1:8000>. Stop the app with Ctrl+C.

### After pulling new code

```bash
python manage.py reset-db
```

This rebuilds the database. Do it whenever you pull new code (the tables may have changed; the app tells you if they have) and before running the app on a later day (flight times are set relative to the moment the database is created, so this gives you a schedule that is in the future).

### Tests

```bash
python -m pytest -q
```

327 tests. The brief's eight tests, plus one more non-functional test, are T01 to T09 in `tests/test_acceptance.py`; expected and actual results are in [`portfolio/08-testing.md`](portfolio/08-testing.md).

## Sign-in accounts (synthetic)

| Role | Email | What they see after signing in |
|---|---|---|
| Dispatcher | `dispatch@skyconnect.test` | Operations dashboard: every flight with gate, status, crew and load |
| Crew scheduler | `crew@skyconnect.test` | Crew roster: assignments, duty times, rest-compliance status |
| Passenger (English, on SC101) | `avery.collins@example.com` | My trips |
| Passenger (Spanish, on SC101) | `lucia.ferrer@example.com` | My trips |
| Passenger (Portuguese, on SC101) | `rafael.moura@example.com` | My trips |
| Passenger (Haitian Creole, on SC101) | `nadege.pierre@example.com` | My trips |
| Passenger (English, on SC210) | `jordan.blake@example.com` | My trips |

The passwords are at the top of `app/seed.py`: `DEMO_STAFF` holds one for each staff account, and all five passengers share `DEMO_PASSENGER_PASSWORD`. Five wrong passwords in a row lock an account for 5 minutes. The lock ends by itself; a correct password during the lock is still refused. `python manage.py reset-db` clears a lock on a demo machine.

## What works so far

| Stage | Owner | Status |
|---|---|---|
| 1. Foundation: project, database schema, synthetic data, flight status board | Shadi | Done |
| 2. Sign-in, sessions and role-based access (passenger, dispatcher, crew scheduler) | Shadi | Done |
| 3. Passenger rebooking workflow (delay, notify, rebook, confirm) | Tarek | Done |
| 4. Crew rest-conflict workflow | Mikey | Done |
| 5. Security, validation and error-handling pass; test evidence | Tijanni | Done |

Each stage lands as a branch that its owner reviews, runs and merges.

## Layout

```
run.py              start the app
manage.py           maintenance commands (reset-db)
app/
  __init__.py       application factory and configuration
  db.py             connection, transaction helper, UTC timestamps, schema version
  schema.sql        database schema (follows the Assignment 3 logical model)
  seed.py           synthetic demo scenario and sign-in accounts
  auth.py           sign-in, sign-out, sessions, role checks (the gateway/identity layer)
  security.py       CSRF tokens, response headers, error pages
  audit.py          append-only audit trail
  validation.py     server-side checks for ids and numbers that arrive from a form or URL
  board.py          public flight status board, /health
  events.py         operational events written on the caller's transaction (outbox)
  passenger.py      passenger portal: My trips, notices, rebooking
  dispatch.py       dispatcher: operations dashboard, delay and cancel a flight
  disruption.py     flight changes and simulated notification delivery
  rebooking.py      passenger rebooking, all-or-nothing
  reservation.py    stand-in for the external reservation system (adapter)
  crew.py           crew scheduler: roster, conflicts, replacement review
  crew_rest.py      crew-rest conflicts reconciled when flight times change
  crew_eligibility.py  duty timing and replacement eligibility (ruleset P117-PROTO-0.1)
  templates/, static/   pages, stylesheet, icons, and the B612 typeface (SIL Open Font License, see static/fonts)
tests/              pytest suite
docs/
  TEAM_CHECKLIST.md who does what, step by step
  PROMPT_LOG.md     prompts used to build the app (final brief, Part 5)
  DESIGN_CHANGES.md where the prototype departs from Assignment 3 and why (Part 4)
  AI_ISSUES.md      problems found in AI-generated output and how they were fixed (Part 7)
  STAGE_3_*.md      stage 3 brief and recorded acceptance results
  STAGE_4_*.md      stage 4 brief, demo script and recorded acceptance results
  STAGE_5_*.md      stage 5 brief, demo script and recorded acceptance results
portfolio/          one file per portfolio section, plus the assembled final PDF
```

## The demo scenario in the seed data

- **SC101 MIA to ATL** is the flight the demo delays. Four of its passengers have sign-in accounts, one per supported language (English, Spanish, Portuguese, Haitian Creole).
- Alternatives to Atlanta: **SC103** has plenty of seats, **SC105** has exactly one, **SC107** is full.
- SC101's captain also flies **SC402 ATL to MIA** the next morning with 10.5 hours of rest in between. Delaying SC101 by more than 30 minutes takes that below the 10-hour minimum. Among the other captains, exactly one (Tomas Ibarra) is rated, available and rested enough to take SC402.

## Stage 3 demonstration

Delay SC101 by 90 minutes with reason `Weather` under Operations. Sign in as
Lucia to see the Spanish notification, open her booking, then choose SC103 and
confirm. To demonstrate a stale offer, open Rafael and Avery's bookings in
separate browser sessions before Avery takes SC105's last seat.

Set `SKYCONNECT_RESERVATION_MODE` to `unavailable` or `unknown` before starting
the app to demonstrate a pending request. Restart in the default mode without
resetting the database, then use **Check pending rebooking** to retry it.
Set `SKYCONNECT_FAILED_CHANNELS` to `PUSH` to simulate fallback or
`PUSH,SMS,EMAIL` to simulate total delivery failure. Delivery is local and synthetic.
The notice templates and the demo reason Weather are localized; other reasons
appear as entered by dispatch.

## Stage 5 demonstration

Follow [`docs/STAGE_5_DEMO.md`](docs/STAGE_5_DEMO.md). To show a refused form, open **Update SC101** on the operations dashboard and submit a delay of 0 minutes; the browser stops this itself, so turn its check off first (in the developer tools, remove `min` and `required` from the two fields) to show the server refusing it. A passenger opening `/ops` shows a refusal. `SKYCONNECT_RESERVATION_MODE=unavailable` shows a pending rebooking. Database failures are shown by running T05 and T09: `python -m pytest -q tests/test_acceptance.py -k "T05 or T09"`.

## How failures are handled

- **Invalid or altered input** is refused with a message that names the problem. Nothing is saved, and the refusal is written to the audit log with a reason code, never the text that was typed.
- **Reservation system unavailable or unclear**: the rebooking is recorded as pending, the original booking and both seat counts stay as they were, and repeating the request does not create a second one.
- **Notification not delivered**: the flight change stands, each failed delivery is recorded, and the dashboard reports how many passengers were actually reached.
- **Database error**: the whole transaction is rolled back, the user sees "Nothing was changed", and the technical detail goes to the server log only.

## Known limits of the prototype

- An audit record is written in the same transaction as the change it describes. If the audit log cannot be written, the change is rolled back: the system refuses to act unrecorded and does not queue audit records for later.

- It runs over plain HTTP on `127.0.0.1`, so the session cookie is not marked Secure. Set `SKYCONNECT_HTTPS=1` when serving it over HTTPS.
- No multi-factor sign-in, password reset or self-registration: accounts come from the seed data only.
- Locking an account after repeated failures means someone who knows an email address can lock that account for 5 minutes at a time.
