# 8. Testing

Owner: Tijanni · Length: one table of at least eight rows, plus the automated-suite result

*Do each test by hand in the browser on the merged `main` branch after `python manage.py reset-db`, and record what actually happened. "Kind" is Functional, Non-functional or Acceptance; all three must appear at least once (tests 3 and 6 work well as acceptance tests: they are what a SkyConnect dispatcher or passenger would sign off). Add a screenshot for the main workflow and for one failure.*

| Test | Requirement | Kind | Expected Result | Actual Result | Pass/Fail |
|---|---|---|---|---|---|
| 1. Successful login (each of the three roles) | NFR-SEC-03 | | | | |
| 2. Invalid login (wrong password; five in a row) | NFR-SEC-03 | | | | |
| 3. Main workflow: delay → notice → rebook → confirmation | FR-PAX-02, FR-PAX-03 | | | | |
| 4. Invalid input (delay of -10, blank reason, letters in the minutes box) | FR-SCH-01 | | | | |
| 5. Database transaction (rebooking changes everything together, or nothing) | FR-PAX-03, NFR-INT-01 | | | | |
| 6. Authorization restriction (passenger refused `/ops`, `/crew` and another passenger's booking) | NFR-SEC-03 | | | | |
| 7. Error or failure condition (reservation system unavailable → "pending") | FR-INT-01, NFR-INT-01 | | | | |
| 8. Non-functional: 58 passengers notified within 90 seconds | NFR-PERF-01 | | | | |

## Automated suite

*Paste the last line printed by `python -m pytest -q` (for example "67 passed in 6.0s") and the date you ran it. One sentence: the suite runs every earlier stage's tests again each time a new stage is added.*
