# 7. AI development process

Owner: Shadi · Length: one paragraph, one table of 8-12 prompts, 3-5 screenshots · Source: `docs/PROMPT_LOG.md`

## How we worked

The application was built in stages, each from a written prompt and delivered on its own branch. Stages 1 and 2 were generated with Claude from Shadi's prompts. Stages 3 and 4 were built by their owners with ChatGPT (Codex) from a written brief; stage 4 was split into phases, each approved before the next began. Before a stage was merged, its owner ran the app against a list of acceptance checks and recorded anything the AI got wrong in `docs/AI_ISSUES.md`. Every stage had to keep all earlier tests passing, so the suite grew from 19 tests to 122 by the end of stage 4 and each new prompt was checked against everything built before it. Stages 1 and 2 were then reviewed line by line against a written specification, and stage 5 was built with Claude from Tijanni's brief, taking the suite to 327. A final prompt redesigned the interface of every page; it was checked page by page against the full suite and a browser run at desktop and phone width, and no test had to change.

## Significant prompts

Prompts are quoted as they were sent. The long stage 4 and review prompts are shown by their opening line; the full text of each is in `docs/PROMPT_LOG.md`.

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
| "Review the Stage 1 foundation of the SkyConnect prototype against this specification and close any gap you find." | Claude (Fable 5.2) | Review of the database and foundation against a six-line specification: for each line, the code that meets it and the test that proves it | Two gaps found and fixed: the audit log could be overwritten, and the timestamp rule covered 6 of 28 columns. 84 tests added (AI issues 8 and 9) |
| "Review Stage 2 (sign-in, sessions and role-based access) against this specification and close any gap you find." | Claude (Fable 5.2) | Security review: for each of eight lines, the threat it addresses, the function that implements it and the test that proves it | Four gaps found and fixed: shared password salts, unaudited forged requests and timeouts, a version-revealing server header, default deny enforced only by a test. 63 tests added (AI issues 10 to 13) |
| *(The stage 5 brief, `docs/STAGE_5_BRIEF.md`, given as the specification with the request to build stage 5)* | Claude (Fable 5.2) | Validation, error handling and the test evidence (stage 5) | A message per invalid field, audited refusals for altered ids, the brief's eight tests plus one automated as T01 to T09 with injected failures; 58 passengers notified in 0.006 s; 327 tests (AI issues 14 and 15) |
| "okay as for the project here isd a ui improvement task improve the ui  by 10 times loop over every page improve it and check rthat the improvement didnt disrupt anyhting then once ytou have done that fore all pages do ur check one more time" | Claude (Opus 5.5) | User interface redesign and regression check | Every page redesigned (typeface, colour, departures board, boarding pass, rest bar, phone layout) with no change in behaviour; three problems in the first draft caught by the checks (AI issue 16); 327 tests |

## Screenshots

![The stage 1 review prompt as sent in the Claude chat: a six-line specification and the instruction to name the code and the test for each line](images/prompt-stage1-review.png)

The stage 1 review prompt as it was sent. It gives the specification line by line and asks for the code and the proving test for each.

![The end of Claude's reply to the stage 1 review prompt: the two places the code fell short, the change made for each, and 206 tests passing](images/reply-stage1-review.png)

The end of the reply to that prompt: the two places the code fell short (the audit log could be overwritten; the timestamp rule covered 6 of 28 columns), the change made for each, and the suite at 206 passed. These are AI issues 8 and 9.

![The end of Claude's reply to the stage 2 review prompt: specification lines mapped to threat, function and test, the four real problems found, and 269 tests passing](images/reply-stage2-review.png)

The end of Claude's reply to the stage 2 review prompt (the prompt itself is in `docs/PROMPT_LOG.md`): each specification line with the threat it addresses, the function that implements it and the test that proves it, then the four real problems found and fixed (AI issues 10 to 13), and the suite at 269 passed. The running result is in section 5.

![Mikey's stage 4 Phase 1 prompt in ChatGPT Codex and the start of the implementation plan it returned](images/prompt-stage4-codex.png)

Mikey's stage 4 Phase 1 prompt in ChatGPT (Codex), as sent; the full text is prompt 6 in `docs/PROMPT_LOG.md`. Codex inspected the repository without changing any file and returned a stage 4 implementation plan, starting with the branch status and the 73-test baseline it would build on.

![Tijanni's ChatGPT chat for stage 5, ending in a stage 5 hardening and tests implementation plan](images/prompt-stage5-chatgpt.png)

Tijanni's ChatGPT chat for stage 5: given his stage 5 requirements and the repository, it returned a hardening and tests plan in eight phases, matching his brief in `docs/STAGE_5_BRIEF.md`. As the reply notes, this exchange came after the stage 5 code was already in the repository; that code was generated in Shadi's Claude session from the same brief (prompt 12).

*Five screenshots are in, the brief's maximum. If Tarek's stage 3 screenshot is added, the stage 2 reply comes out so the section stays at five.*
