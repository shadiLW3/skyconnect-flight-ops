# 7. AI development process

Owner: Shadi · Length: one paragraph, one table of 8-12 prompts, 3-5 screenshots · Source: `docs/PROMPT_LOG.md`

## How we worked

The application was built in stages, each from a written prompt and delivered on its own branch. Stages 1 and 2 were generated with Claude from Shadi's prompts. Stages 3 and 4 were built by their owners with ChatGPT (Codex) from a written brief; stage 4 was split into phases, each approved before the next began. Before a stage was merged, its owner ran the app against a list of acceptance checks and recorded anything the AI got wrong in `docs/AI_ISSUES.md`. Every stage had to keep all earlier tests passing, so the suite grew from 19 tests to 122 and each new prompt was checked against everything built before it.

## Significant prompts

Prompts are quoted as they were sent. The long stage 4 prompts are shown by their opening line; the full text of each is in `docs/PROMPT_LOG.md`.

| Prompt | AI Tool | Purpose | Result/Change |
|---|---|---|---|
| *(Assignments 1-3 and the final brief attached)* "here is all this", then "honestly if you can get it all done let me know if you need creative input lmk" | Claude (Fable 5.2) | Initial application setup and database generation | Flask project; SQLite schema following the Assignment 3 logical model; synthetic scenario of 8 flights, 413 passengers and 18 pilots; public flight status board; 19 tests |
| "whatr do the specifications say" *(about the proposed workflow and stack)*, then "do sql lite" | Claude (Fable 5.2) | Check the proposed stack against the brief and Assignment 3 before building on it | Confirmed the brief fixes no stack; SQLite chosen in place of PostgreSQL and recorded as design change 1 |
| "okay continue with the login" | Claude (Fable 5.2) | Authentication, sessions and role-based authorisation | Sign-in with lockout, server-side sessions, CSRF tokens, security headers, error pages, one workspace per role, denied attempts audited; 67 tests. Two problems found and fixed on review (AI issues 2 and 3) |
| "yo yo so i need to work on this assignment attatcehd. i also have attatcehd the git hub repo that includes the instructins for my part. complete it." | ChatGPT (Codex) | The SkyConnect passenger workflow (stage 3) | Dispatcher delay and cancellation, simulated notifications in four languages, transactional rebooking through the reservation adapter, pending and retry handling; 73 tests (AI issue 4) |
| "Proceed with Phase 1 and Phase 2 of your proposed plan only." | ChatGPT (Codex) | Crew-rest business logic and its integration with stage 3 (stage 4) | Duty times recalculated from revised flight estimates, rest conflicts detected and alerted, conflicts reconciled when a delay is revised or the flight cancelled; 85 tests. Debugging: a saved delay left stale duty times (AI issue 5) |
| "Proceed with Phase 3 of the approved implementation plan: Replacement Eligibility, Transactional Reassignment, and Dispatch Escalation." | ChatGPT (Codex) | Security and transaction integrity of the reassignment (stage 4) | Eligibility rechecked on the server at confirmation, forged and stale requests refused, reassignment atomic with rollback, escalation to dispatch when nobody is legal; 121 tests (AI issues 6 and 7) |
| "Proceed with Phase 4: Final User Interface, Integration Review, and Acceptance Testing." | ChatGPT (Codex) | User interface and acceptance testing (stage 4) | Open-conflict summary and clearer replacement review; 15 acceptance checks run in Chrome against the running app; 122 tests |
| "Proceed with Phase 5: Portfolio Documentation, Traceability, Delivery Planning, and Submission Preparation." | ChatGPT (Codex) | Trace the prototype back to Assignments 1-3 and plan delivery | Traceability matrix, product backlog and sprint plan drafted from the working code and its tests |

*Stage 5 will add one or two prompts (validation, error handling and the test evidence), bringing the table to 9 or 10.*

## Screenshots

*Still needed, three to five in total, each showing a prompt as it was sent and what came back:*

- *Shadi: the stage 1 or stage 2 prompt in the Claude chat with the reply that lists what was built.*
- *Tarek: the stage 3 prompt in Codex with its result.*
- *Mikey: one stage 4 prompt in Codex with its response, diff or test output.*
- *Tijanni: the stage 5 prompt with its result.*
