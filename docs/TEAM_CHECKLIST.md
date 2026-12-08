# Team checklist

Who does what for the final assignment. Each person owns one build stage and three portfolio parts. Tick a box by editing this file and changing `[ ]` to `[x]`.

## How a build stage works

Every stage after the first lands as a branch (`stage-2-login`, `stage-3-rebooking`, and so on). The stage owner:

1. Writes the prompt for the stage in their own words and sends it (or passes it to Shadi to send). Screenshot the prompt and the result for the prompt log.
2. Opens a pull request from the stage branch on GitHub.
3. Pulls the branch, runs the app and the tests, and tries to break the feature using the checks listed under their name below.
4. Writes up anything the AI got wrong in `docs/AI_ISSUES.md` (Problem, Why it mattered, Corrective prompt or action, Result) and asks for the fix.
5. Merges the pull request from their own account once it holds up.

Any team member can be asked to explain any part in the demo, so read the other stages' pull requests as they merge.

## Everyone

- [ ] Accept the GitHub invitation to `shadiLW3/skyconnect-flight-ops`
- [ ] Clone the repo, follow the README, and get the app and the tests running locally
- [ ] Read `docs/DESIGN_CHANGES.md` so you can explain where the prototype differs from Assignment 3 and why
- [ ] Add two or three lines to the portfolio's lessons-learned section
- [ ] Rehearse the full demo once as a team (the brief's eight demo items)
- [ ] Submit your individual peer evaluation (separate from the group submission)

## Shadi Latif

Build: foundation, then login and roles

- [x] Stage 1: project, database schema, synthetic data, flight status board
- [ ] Stage 2: own login and role-based access
  - [ ] Each of the three roles (passenger, dispatcher, crew scheduler) can sign in and lands on its own page
  - [ ] A wrong password is refused with a message that does not reveal whether the e-mail exists
  - [ ] Repeated failures lock the account for a while
  - [ ] A passenger who types a dispatcher or scheduler URL is refused

Portfolio

- [ ] Prompt log (Part 5): trim `docs/PROMPT_LOG.md` to the 8-12 most significant prompts and collect 3-5 screenshots from the team
- [ ] AI development declaration table (tool, how used, major output, limitation, how verified)
- [ ] Run instructions: confirm the README steps work on a clean machine
- [ ] Assemble the final portfolio PDF and the submission bundle; keep a backup copy in Teams

## Tarek Eltantawy

Build: passenger rebooking workflow

- [ ] Stage 3: own the passenger workflow
  - [ ] Dispatcher delays SC101 and every booked passenger gets a notice in their own language within 90 seconds
  - [ ] An affected passenger sees SC103 and SC105 as alternatives; SC107 (full) cannot be chosen
  - [ ] Confirming a rebooking moves the booking, updates both flights' seat counts together, and shows a confirmation
  - [ ] With the reservation system switched to "unavailable", the rebooking shows as pending and is never shown as confirmed
  - [ ] Two passengers going for the last seat on SC105: exactly one gets it

Portfolio

- [ ] Executive summary and the SkyConnect problem (sections 1-2)
- [ ] Key requirements: the subset the prototype implements (section 3)
- [ ] Final architecture and database design, with the editable diagram sources (section 4)
- [ ] Feedback received and improvements made (Part 1 table, section 13)

## Mikey Ulleweit

Build: crew rest-conflict workflow

- [ ] Stage 4: own the crew workflow
  - [ ] Delaying SC101 by more than 30 minutes flags its captain's SC402 assignment as a rest conflict
  - [ ] The crew scheduler sees an alert for it without refreshing by hand more than once
  - [ ] The replacement list offers only pilots who are rated, available and rested; the three seeded "wrong" captains are excluded for the right reasons
  - [ ] Assigning a replacement records an event and an audit entry with who, when and why
  - [ ] An illegal assignment cannot be forced through

Portfolio

- [ ] Implementation traceability matrix (Part 4, section 6)
- [ ] Design changes and the Architecture Decision Log note, from `docs/DESIGN_CHANGES.md`
- [ ] Product backlog, 12-15 items (Part 8, section 10)
- [ ] Sprint plan in 3-week sprints (Part 9, section 11)

## Tijanni Clarke

Build: security, validation, error handling and the test suite

- [ ] Stage 5: own the hardening pass
  - [ ] Bad input is refused with a clear message: negative or absurd delays, a missing reason, a flight or booking id that was tampered with
  - [ ] A passenger cannot view or rebook another passenger's booking
  - [ ] Failures show a friendly error page, never a stack trace
  - [ ] The eight tests the brief lists, plus one non-functional test, all run and their actual results are recorded

Portfolio

- [ ] Testing table: Test, Requirement, Expected, Actual, Pass/Fail (Part 6, section 8)
- [ ] AI problems discovered and corrected, at least three, from `docs/AI_ISSUES.md` (Part 7, section 9)
- [ ] Project timeline (Part 10)
- [ ] Staffing and budget at $100/hour plus 30% overhead (Part 11, section 12)
