# SkyConnect Smart Flight Operations: prototype

ECE 412 / CSC 431 final group assignment, Team Rocket (Tijanni Clarke, Tarek Eltantawy, Shadi Latif, Mikey Ulleweit).

A local, working prototype of the system designed in Assignments 1-3. All data is synthetic.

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

Then open <http://127.0.0.1:8000>.

### Before a demo

Flight times are set relative to the moment the database is created, so rebuild it on demo day to get a schedule that is in the future:

```bash
python manage.py reset-db
```

### Tests

```bash
python -m pytest -q
```

## What works so far

| Stage | Owner | Status |
|---|---|---|
| 1. Foundation: project, database schema, synthetic data, flight status board | Shadi | Done |
| 2. Login and role-based access (passenger, dispatcher, crew scheduler) | Shadi | Next |
| 3. Passenger rebooking workflow (delay, notify, rebook, confirm) | Tarek | Planned |
| 4. Crew rest-conflict workflow | Mikey | Planned |
| 5. Security, validation and error-handling pass; test evidence | Tijanni | Planned |

Each stage lands as a branch that its owner reviews, runs and merges. The full split, including portfolio parts and what each owner should check, is in [`docs/TEAM_CHECKLIST.md`](docs/TEAM_CHECKLIST.md).

Demo sign-in accounts already exist in the database (see `DEMO_STAFF` and `DEMO_PASSENGERS` in `app/seed.py`); the login page arrives in stage 2.

## Layout

```
run.py              start the app
manage.py           maintenance commands (reset-db)
app/
  __init__.py       application factory
  db.py             connection, transaction helper, UTC timestamp helpers
  schema.sql        database schema (follows the Assignment 3 logical model)
  seed.py           synthetic demo scenario
  board.py          public flight status board, /health
  templates/, static/
tests/              pytest suite
docs/
  TEAM_CHECKLIST.md who owns which stage and portfolio part, with checkboxes
  PROMPT_LOG.md     prompts used to build the app (final brief, Part 5)
  DESIGN_CHANGES.md where the prototype departs from Assignment 3 and why (Part 4)
  AI_ISSUES.md      problems found in AI-generated output and how they were fixed (Part 7)
```

## The demo scenario in the seed data

- **SC101 MIA to ATL** is the flight the demo delays. Four of its passengers have sign-in accounts, one per supported language (English, Spanish, Portuguese, Haitian Creole).
- Alternatives to Atlanta: **SC103** has plenty of seats, **SC105** has exactly one, **SC107** is full.
- SC101's captain also flies **SC402 ATL to MIA** the next morning with 10.5 hours of rest in between. Delaying SC101 by more than 30 minutes takes that below the 10-hour minimum. The reserve captains are set up so that one is legal, one has too little rest, one is not rated on the aircraft and one is on leave.
