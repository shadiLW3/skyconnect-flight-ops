# 14. Lessons learned

Owners: everyone · Length: two or three lines each

*Write your own, about your own stage or portfolio part: something that went differently from what you expected, and what you would do next time. Specific beats general.*

## Shadi

The first sign-out code passed every one of its tests while leaving the session valid on the server. It was caught by reading the code against our own design notes, not by a test, so passing tests only prove what the tests ask.
Short, casual prompts were enough to get working code for stages 1 and 2, but they left a thin prompt record. Next time I would write the acceptance checks first and build the prompt around them, the way the stage 4 phases were run.

## Tarek

The last-seat scenario shows how an accurate seat count can become stale before a passenger confirms. Checking and updating inventory together protects both bookings. For a future integration, I would test an ambiguous reservation response before connecting the live provider.

## Mikey

The regression tests showed how a saved delay could look correct on the flight board while the crew check still used an outdated release time.
The forged replacement-choice check also showed why confirmation must recheck eligibility on the server. I would test both cases earlier in the next AI-assisted workflow.

## Tijanni

The hardening and testing stage reinforced that a functioning application is not necessarily a secure or reliable one. Server-side validation, authorization checks, and transaction rollback are essential for preventing invalid inputs, unauthorized access, and inconsistent database states. In future AI-assisted development, I would incorporate security, failure-handling, and performance tests earlier rather than leaving them until the final stage.
