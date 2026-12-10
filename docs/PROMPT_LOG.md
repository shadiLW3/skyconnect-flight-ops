# Prompt log

Final brief, Part 5: the significant prompts used to build the application. Prompts are recorded as they were sent. The brief asks for roughly 8-12 of these in the portfolio plus 3-5 screenshots of the prompt-to-code process, so take a screenshot of the chat at each stage.

| # | Prompt | AI tool | Purpose | Result / change |
|---|---|---|---|---|
| 1 | *(Assignments 1-3, the Assignment 3 diagrams, the Assignment 3 brief and the final brief attached)* "here is all this", followed by "honestly if you can get it all done let me know if you need creative input lmk" | Claude (Fable 5.2, claude.ai) | Initial application setup and database generation | Claude read all six documents and proposed building in stages. Stage 1 delivered: Flask project, SQLite schema with 12 tables following the Assignment 3 logical model, synthetic seed scenario (8 flights, 413 passengers, 18 pilots, 7 sign-in accounts), public flight status board, health check, 19 passing tests |
| 2 | "whatr do the specifications say" *(about the proposed workflow and stack)*, then "do sql lite" | Claude (Fable 5.2, claude.ai) | Check the proposed stack against the brief and Assignment 3 before building on it | Claude reported that the brief fixes no stack and that SQLite is the one visible departure from the Assignment 3 database choice. Team chose SQLite; recorded as change 1 in `DESIGN_CHANGES.md` |
| 3 | "also if you could make a repo and add there guys to it" *(GitHub usernames supplied)*, then "like make the gitgub repo and invite people" | Claude (Fable 5.2, claude.ai, working in Chrome) | Source control and team access | Private repository `shadiLW3/skyconnect-flight-ops` created, stage 1 pushed, collaborator invitations sent to the three teammates. Shadi completed GitHub's e-mail identity check himself; Claude could not, and did not, enter the code |
| 4 | "okay continue with the login" | Claude (Fable 5.2, claude.ai) | Authentication, sessions and role-based authorisation (stage 2) | Sign-in page with hashed passwords, a single generic failure message, lockout after 5 wrong passwords, server-side sessions with a 30-minute idle timeout, CSRF tokens on every form, security headers, friendly error pages, and one workspace per role (My trips, Operations dashboard, Crew roster) with every denied attempt audited. 48 new tests (67 in total). Claude's own review found and fixed two problems before delivery; see items 2 and 3 in `AI_ISSUES.md` |
| 5 | “yo yo so i need to work on this assignment attatcehd. i also have attatcehd the git hub repo that includes the instructins for my part. complete it.” | ChatGPT (Codex) | Build Tarek’s passenger recovery workflow and portfolio sections from the final brief and team checklist | Used the seven-sentence [Stage 3 implementation brief](STAGE_3_BRIEF.md) to build dispatch disruption, mock notifications, transactional rebooking and acceptance tests. |
| 6 | “Proceed with Phase 1 and Phase 2 of your proposed plan only.” [Full prompt below](#stage-4-development-prompt) | ChatGPT (Codex) | Verify the Stage 3 baseline and implement the Stage 4 crew-rest detection foundation | Recorded the [Stage 4 brief](STAGE_4_BRIEF.md), verified the 73-test baseline, and implemented transactional duty updates, conflict alerts, and reconciliation for revised delays and cancellations. See [AI issue 5](AI_ISSUES.md#5-a-previously-saved-delay-could-leave-stale-crew-duty-times-stage-4). |
| 7 | “Proceed with Phase 3 of the approved implementation plan: Replacement Eligibility, Transactional Reassignment, and Dispatch Escalation.” [Full prompt below](#stage-4-phase-3-development-prompt) | ChatGPT (Codex) | Build and test the next stage of the crew coverage workflow | Verified the 85-test baseline and added candidate eligibility, protected review and confirmation, transactional reassignment, and dispatch coverage-gap alerts. |
| 8 | “Proceed with Phase 4: Final User Interface, Integration Review, and Acceptance Testing.” [Full prompt below](#stage-4-phase-4-development-prompt) | ChatGPT (Codex) | Finish the scheduler interface and verify the complete workflow | Verified the 121-test baseline and added an open-conflict summary and a clearer replacement review. See [Stage 4 verification](STAGE_4_RESULTS.md) for observed results and screenshots. |
| 9 | “Proceed with Phase 5: Portfolio Documentation, Traceability, Delivery Planning, and Submission Preparation.” [Full prompt below](#stage-4-phase-5-development-prompt) | ChatGPT (Codex) | Reconcile the approved AI-assisted implementation plan and Codex code with the original course evidence | Compared the working prototype and its tests with Assignments 1–3 and the professor’s final brief. Completed Mikey’s assigned portfolio drafts, added the genuine Stage 4 application screenshots, and prepared the demo and delivery plan. |
| 10 | “Review the Stage 1 foundation of the SkyConnect prototype against this specification and close any gap you find.” [Full prompt below](#stage-1-review-prompt) | Claude (Fable 5.2, claude.ai) | Check the stage 1 foundation line by line against a written specification, add a test for every line without one, and fix any shortfall | Found the audit log could be overwritten with `INSERT OR REPLACE` and that the timestamp rule covered 6 of 28 columns. Fixed both in the schema, added 84 tests in `tests/test_foundation_spec.py`. See [AI issues 8 and 9](AI_ISSUES.md). |
| 11 | “Review Stage 2 (sign-in, sessions and role-based access) against this specification and close any gap you find.” [Full prompt below](#stage-2-review-prompt) | Claude (Fable 5.2, claude.ai) | Check sign-in, sessions and access control line by line, naming the threat, the implementing function and the proving test for each | Found shared password salts, unaudited forged requests and timeouts, a version-revealing `Server` header, and default deny enforced only by a test. Fixed all four, added 63 tests in `tests/test_auth_spec.py`. See [AI issues 10 to 13](AI_ISSUES.md). |
| 12 | *(The stage 5 brief, [`docs/STAGE_5_BRIEF.md`](STAGE_5_BRIEF.md), written by Tijanni, given to Claude in Shadi's session as the specification, with the request to build stage 5 and complete its portfolio sections.)* | Claude (Fable 5.2, claude.ai) | Stage 5: validate every form on the server, audit every refusal, leave a known state after every failure, and automate the brief's eight tests plus one non-functional test | Strict validation with a message per field, audited refusals for altered ids, 57 acceptance tests (T01 to T09) with injected database, reservation and notification failures; notification time measured at 0.006 s for 58 passengers; 327 tests in total. Portfolio sections 8, 9, 11b and 12 drafted. See [AI issues 14 and 15](AI_ISSUES.md) and [the recorded results](STAGE_5_RESULTS.md). |
| 13 | “okay as for the project here isd a ui improvement task improve the ui  by 10 times loop over every page improve it and check rthat the improvement didnt disrupt anyhting then once ytou have done that fore all pages do ur check one more time” | Claude (Opus 5.5, claude.ai) | Interface redesign across every page, checked page by page and then as a whole | New visual design on all pages: the open cockpit-display typeface B612, airport-sign yellow for each page's main action, a departures board, boarding pass, rest bar and stacked tables on phones. No behaviour changed and no test edited; 327 tests still pass. See [AI issue 16](AI_ISSUES.md). |
| 14 | *(Tijanni's stage 5 requirements with the repository attached; the screenshot in portfolio section 7 shows the prompt collapsed, and its full text was not supplied.)* | ChatGPT (Tijanni) | Plan stage 5 hardening and tests against the repository | An eight-phase plan (baseline, validation, security, failure handling, transactions, automated tests, documentation, submission). The reply notes the stage 5 implementation was already in the repository by then. |
| 15 | “Please unless instructed I don’t want comments in the code” | Claude (Opus 5.5, claude.ai) | Remove the comments from the code | Every comment and docstring removed from the Python, SQL, CSS and template files. The usage text `manage.py` prints was kept, as a constant. No behaviour changed: apart from that usage text, each Python file's syntax tree is identical once the removed text is set aside, the schema builds the same tables, constraints and triggers, and the same 327 tests pass on Python 3.9 and 3.13. |

## Stage 4 development prompt

> I approve the proposed Stage 4 implementation plan, subject to the clarifications below.
>
> **Requirement clarifications**
>
> - FR-CREW-01 concerns assigning qualified, available, and legally eligible crew.
> - FR-CREW-02 concerns crew-rest compliance, prevention of illegal assignments, and proactive conflict warnings.
> - FR-CREW-03 concerns detecting coverage gaps, identifying legal and qualified replacements, and allowing a scheduler to assign and notify a replacement.
> - All three are Must Have requirements from Assignment 1.
> - The prototype implements a simplified subset of these requirements, not comprehensive FAA Part 117 compliance.
> - Assignment 2's Detect and Resolve Crew Coverage Gap use case includes replacement crew notification. Determine whether this can be supported by the existing architecture without unnecessary scope expansion. Otherwise document it as partial coverage.
> - Ensure cancellation handling does not leave invalid or actionable crew-rest conflicts.
> - Any time-based restrictions must be compatible with the synthetic demonstration data and deterministic automated tests.
>
> **Proceed with Phase 1 and Phase 2 of your proposed plan only.**
>
> ### Phase 1 — Brief and baseline
>
> 1. Confirm that the current branch remains `stage-4-crew-rest`.
> 2. Confirm that the working tree is clean before implementation.
> 3. Create `docs/STAGE_4_BRIEF.md` using the five-to-eight-sentence format required by TEAM_CHECKLIST.md.
> 4. Record this actual development prompt in the appropriate prompt documentation, following the existing team conventions.
> 5. Run the complete baseline test suite using the repository's isolated test fixtures.
> 6. Confirm that all 73 existing tests pass before modifying application logic.
>
> ### Phase 2 — Crew-rest calculation and delay integration
>
> Implement the crew-rest detection foundation described in your proposed plan.
>
> Specifically:
>
> 1. Reuse the existing P117-PROTO-0.1 ruleset and duty-time conventions.
> 2. Calculate duty reporting and release times using revised flight estimates.
> 3. Recalculate affected crew assignments when a dispatcher submits a flight delay.
> 4. Ensure revised delays are relative to the original schedule rather than accumulating incorrectly.
> 5. Detect rest periods below 10 hours, including overlapping duties.
> 6. Treat exactly 10 hours as satisfying the prototype rule.
> 7. Flag the correct downstream assignment when a conflict occurs.
> 8. Create or update the associated crew scheduler alert.
> 9. Record correlated operational events and appropriate audit records.
> 10. Prevent duplicate open alerts when the same disruption is submitted repeatedly.
> 11. Reconcile existing conflicts when a revised delay restores sufficient rest.
> 12. Handle cancelled flights consistently and document the selected prototype behavior.
> 13. Integrate this logic with Stage 3's existing transactional disruption workflow.
>
> If extracting the shared event writer into `app/events.py` is necessary to avoid circular imports, perform only that minimal behavior-preserving refactor.
>
> Do not introduce unnecessary dependencies or redesign the existing database.
>
> ### Required tests
>
> Add automated tests covering:
>
> - A 20-minute SC101 delay produces no crew-rest conflict.
> - A 30-minute SC101 delay leaves exactly 10 hours of rest and produces no conflict.
> - A 90-minute SC101 delay produces a conflict for Elena Marlowe's SC402 assignment with 9 hours of rest.
> - Both affected pilots' duty times are correctly updated.
> - Repeated delays do not create duplicate open alerts.
> - Revised delays do not accumulate incorrectly.
> - Shortened delays correctly reconcile existing conflicts.
> - Overlapping duties are detected.
> - Operational events and audit records are correct.
> - Relevant cancellation behavior.
> - Existing Stage 1–3 functionality remains operational.
>
> Run the entire test suite after implementation, not just the newly created tests.
>
> ### Engineering constraints
>
> - Preserve all existing Stage 1–3 functionality.
> - Follow the existing Flask, SQLite, Jinja, and Pytest conventions.
> - Use existing transaction and security infrastructure.
> - Make only changes necessary for Stage 4.
> - Do not modify other branches.
> - Do not commit, push, or merge.
> - Do not fabricate test results, AI defects, screenshots, or evidence.
> - Record actual problems encountered and corrective actions.
>
> ### Completion report
>
> When finished, provide:
>
> 1. Summary of implemented functionality.
> 2. Every file created or modified and why.
> 3. Explanation of the crew-rest calculation.
> 4. Explanation of the Stage 3 integration.
> 5. Complete automated test results.
> 6. Any genuine defects discovered and corrected.
> 7. Architectural decisions or deviations from the original plan.
> 8. Outstanding risks or limitations.
> 9. Current Git status.
> 10. Remaining work for subsequent phases.
>
> Stop after Phase 2. Do not implement replacement confirmation, the replacement-selection interface, or the final portfolio documentation yet. Wait for my approval before proceeding to Phase 3.

## Stage 4 Phase 3 development prompt

> I approve the completed Stage 4 Phase 1 and Phase 2 implementation.
>
> The reported baseline is now 85 passing tests, including all 73 original Stage 1–3 tests and 12 new crew-rest tests.
>
> Proceed with Phase 3 of the approved implementation plan: Replacement Eligibility, Transactional Reassignment, and Dispatch Escalation.
>
> Before implementation, review your existing Phase 2 changes and confirm that they remain consistent with TEAM_CHECKLIST.md, STAGE_4_BRIEF.md, the existing database schema, and the original Stage 4 implementation plan.
>
> ## 1. Replacement eligibility engine
>
> Implement a reusable server-side replacement eligibility service using the existing crew records, flight records, duty assignments, and P117-PROTO-0.1 ruleset.
>
> Evaluate each candidate against:
>
> - Required crew rank and assigned seat.
> - Aircraft type qualification.
> - Current availability status.
> - Existing flight and duty assignments.
> - Duplicate assignment restrictions.
> - Duty overlap.
> - Minimum 10-hour rest requirement before the proposed duty.
> - Minimum 10-hour rest requirement after the proposed duty, when a subsequent duty exists.
> - Relevant completed duties that still affect rest.
> - Current flight estimates rather than stale scheduled duty times.
>
> Exclude the original conflicted assignee from replacement choices.
>
> Return explicit and accurate reasons for candidate ineligibility.
>
> Do not introduce unmodeled geographical positioning, travel-time, or regulatory requirements.
>
> The simplified ruleset must not be represented as comprehensive FAA Part 117 compliance.
>
> ## 2. Seeded acceptance scenario
>
> Verify the following expected decisions against the actual seed data:
>
> - Tomas Ibarra: eligible.
> - Priya Nand: ineligible because of insufficient rest.
> - Marcus Oyelaran: ineligible because of aircraft qualification mismatch.
> - Hannah Lindqvist: ineligible because she is on leave.
>
> Confirm that all other seeded candidates are evaluated using the actual business rules, rather than hardcoding these names or expected results.
>
> Tomas should be the only eligible replacement captain for SC402 in the seeded 90-minute SC101 delay scenario.
>
> ## 3. Transactional reassignment
>
> Implement authorized crew scheduler confirmation of an eligible replacement.
>
> Use the existing database transaction infrastructure.
>
> Inside the transaction:
>
> 1. Reload the open crew conflict alert.
> 2. Reload the affected flight and active crew assignment.
> 3. Verify that the flight and assignment remain actionable.
> 4. Verify that the requested candidate exists.
> 5. Revalidate all replacement eligibility conditions against current database state.
> 6. Reject stale, manipulated, duplicate, unauthorized, or ineligible requests.
> 7. Mark the original assignment as REPLACED.
> 8. Create the replacement ACTIVE and LEGAL assignment.
> 9. Resolve the associated crew-rest conflict alert.
> 10. Resolve any related dispatch coverage-gap alerts.
> 11. Record the CrewAssignmentChanged operational event.
> 12. Record the audit entry with actor, timestamp, reason, and old and new assignment details.
> 13. Recheck any affected neighboring duties and relevant open conflicts.
>
> All successful reassignment changes must commit atomically.
>
> An unexpected failure must roll back the entire reassignment.
>
> Prevent duplicate active crew assignments and duplicate confirmations.
>
> Any duty-report cutoff must work with the synthetic demonstration data and deterministic tests. Do not introduce a wall-clock dependency that makes the demonstration unusable.
>
> ## 4. Dispatch escalation
>
> If no eligible replacement exists:
>
> - Keep the crew-rest conflict open.
> - Create a CREW_GAP alert targeting dispatch using the existing alert infrastructure.
> - Prevent duplicate open escalation alerts.
> - Preserve the unresolved assignment state.
> - Do not silently assign an ineligible pilot.
> - Reconcile escalation alerts when replacement availability changes, sufficient rest is restored, a valid replacement is assigned, or the associated flight is cancelled.
>
> Use the existing schema wherever possible.
>
> ## 5. Authorization and error handling
>
> Reuse the existing authentication, role-based access, CSRF protection, audit infrastructure, and error handlers.
>
> Only an authorized crew scheduler may confirm a replacement.
>
> Treat all submitted identifiers as untrusted.
>
> Revalidate the request on the server even if the browser interface already filters ineligible candidates.
>
> Use parameterized SQL and preserve existing security conventions.
>
> Implement the protected review and confirmation endpoints necessary to exercise the workflow, but defer final dashboard design and visual polish to Phase 4.
>
> ## 6. Required automated testing
>
> Extend the existing test suite to cover at least:
>
> - Tomas is the only eligible seeded replacement captain.
> - Priya is rejected for insufficient rest.
> - Marcus is rejected for aircraft qualification mismatch.
> - Hannah is rejected for availability.
> - Incorrect crew rank is rejected.
> - Duty overlap is rejected.
> - Exactly 10 hours of rest is accepted.
> - Insufficient rest after the proposed duty is rejected.
> - Successful reassignment.
> - Original assignment marked REPLACED.
> - Replacement assignment marked ACTIVE and LEGAL.
> - Conflict alert resolution.
> - Correct operational event and audit record.
> - Unauthorized reassignment.
> - Missing or invalid CSRF token.
> - Manipulated candidate identifier.
> - Candidate eligibility changing after the review page loads.
> - Duplicate confirmation.
> - Cancelled flight reassignment rejected.
> - No eligible replacement and dispatch escalation.
> - Duplicate escalation prevention.
> - Escalation reconciliation.
> - Forced transaction failure and complete rollback.
> - Existing Stage 1–3 and Phase 2 functionality preserved.
>
> Test both the service layer and protected application routes where appropriate.
>
> Run the complete automated test suite after implementation.
>
> ## 7. Engineering constraints
>
> - Stay on stage-4-crew-rest.
> - Preserve all existing application functionality.
> - Reuse existing architecture and coding conventions.
> - Avoid unnecessary schema changes, dependencies, and refactoring.
> - Do not overwrite teammates' work.
> - Use synthetic data only.
> - Do not hardcode acceptance scenario results.
> - Do not fabricate AI issues, prompts, screenshots, or test results.
> - Record actual defects and their verified corrections.
> - Record this significant prompt in the existing prompt documentation.
> - Do not commit, push, merge, or modify other branches.
>
> ## 8. Completion report
>
> After implementation, provide:
>
> 1. Summary of completed functionality.
> 2. All created and modified files.
> 3. Explanation of replacement eligibility rules.
> 4. Verified results for each seeded candidate.
> 5. Explanation of transactional reassignment.
> 6. Explanation of dispatch escalation and reconciliation.
> 7. Security and authorization verification.
> 8. Full automated test results.
> 9. Genuine defects discovered and corrected.
> 10. Architectural decisions and limitations.
> 11. Current Git status.
> 12. Remaining work for Phase 4.
>
> Stop after Phase 3. Do not complete the final scheduler dashboard, visual polish, or portfolio documentation yet. Wait for my approval before proceeding.

## Stage 4 Phase 4 development prompt

> I approve the reported completion of Stage 4 Phase 3.
>
> The current reported test baseline is 121 passing tests, including all 73 original Stage 1–3 tests and 48 new Stage 4 tests.
>
> Proceed with Phase 4: Final User Interface, Integration Review, and Acceptance Testing.
>
> ## 1. Final crew scheduler interface
>
> Review and improve the existing crew scheduler dashboard and conflict review page.
>
> The scheduler dashboard should clearly display:
>
> - Current crew assignments.
> - Open crew-rest conflicts.
> - Affected pilot, flight number, assigned seat, and route.
> - Actual rest versus the required minimum rest.
> - Conflict status.
> - A clear action to review replacement candidates.
>
> The replacement review page should clearly display:
>
> - The affected flight and original crew member.
> - The reason the assignment is in conflict.
> - Eligible replacement candidates.
> - Read-only explanations for ineligible candidates.
> - A clear confirmation action.
> - An appropriate message when no eligible replacement exists.
> - Confirmation and error messages consistent with the existing application.
>
> Maintain the existing SkyConnect visual identity, navigation, typography, colors, and responsive layout. Do not redesign the entire application or unnecessarily modify teammates' interfaces.
>
> Use accessible labels and readable status indicators that do not rely exclusively on color.
>
> ## 2. Dispatcher integration
>
> Verify that the dispatcher dashboard:
>
> - Continues to support Stage 3 flight disruptions.
> - Displays open crew coverage gaps.
> - Displays the current active crew assignments.
> - Displays Tomas Ibarra as the SC402 captain after successful reassignment.
> - Reflects resolved coverage gaps correctly.
>
> Preserve all passenger disruption and rebooking functionality.
>
> ## 3. Full code review
>
> Review all cumulative Stage 4 changes before final acceptance testing.
>
> Pay particular attention to:
>
> - Rest calculations and scheduled duty ordering.
> - Current estimated flight times.
> - Replacement eligibility.
> - Stale conflict reviews.
> - Duplicate submissions.
> - Unauthorized access and malformed input.
> - CSRF protection.
> - SQL injection prevention.
> - Transaction atomicity.
> - Alert reconciliation.
> - Event and audit consistency.
> - Cancellation behavior.
> - Compatibility with the existing application.
>
> Verify that any time-based restrictions work with the synthetic demonstration data. Do not weaken the business rules simply to make a demonstration pass.
>
> Avoid speculative refactoring or unnecessary scope expansion.
>
> ## 4. Browser acceptance testing
>
> Use a fresh, isolated synthetic demonstration database. Do not delete or overwrite an existing working database without explicit authorization.
>
> Exercise the complete application workflow using the actual running application and separate authenticated dispatcher and scheduler sessions.
>
> Verify:
>
> 1. A 20-minute SC101 delay produces no crew-rest conflict.
> 2. A 30-minute delay produces exactly 10 hours of rest and no conflict.
> 3. A 90-minute delay produces Elena Marlowe's SC402 conflict with nine hours of rest.
> 4. The scheduler sees the conflict and can review replacements.
> 5. Tomas Ibarra is the only eligible replacement captain.
> 6. Priya Nand, Marcus Oyelaran, and Hannah Lindqvist have accurate rejection reasons.
> 7. An authorized scheduler can assign Tomas.
> 8. Elena's original assignment is marked REPLACED.
> 9. Tomas's replacement assignment is ACTIVE and LEGAL.
> 10. The scheduler conflict is resolved.
> 11. The dispatcher dashboard displays Tomas as SC402 captain.
> 12. Unauthorized and manipulated reassignment requests are rejected.
> 13. No eligible replacement results in an unresolved conflict and dispatcher escalation.
> 14. Database events and audit records correctly reflect the workflow.
> 15. Existing passenger disruption and rebooking functionality remains operational.
>
> If you cannot perform actual browser testing, explicitly state that limitation and provide exact manual testing instructions for me. Do not present automated route tests as completed browser testing.
>
> ## 5. Automated verification
>
> Run the entire automated test suite.
>
> Preserve all 121 existing passing tests and add additional tests only where meaningful coverage is missing.
>
> Run Git whitespace checks and inspect the final diff for unintended changes.
>
> ## 6. Demonstration evidence
>
> Identify the best two or three application screenshots for my Stage 4 contribution to portfolio/05-working-application.md.
>
> The preferred screenshots are:
>
> - Crew scheduler dashboard showing Elena's SC402 rest conflict.
> - Replacement review page showing Tomas as eligible and other candidates' rejection reasons.
> - Dispatcher dashboard showing Tomas as the new SC402 captain after reassignment.
>
> Capture genuine application screenshots if browser capabilities permit. Otherwise, give me precise instructions for capturing them manually.
>
> Do not fabricate screenshots or substitute mockups for the running application.
>
> ## 7. Development documentation
>
> Create docs/STAGE_4_RESULTS.md following the existing Stage 3 results format.
>
> Document actual verification results, acceptance criteria, test outcomes, architectural limitations, and any outstanding manual verification.
>
> Update the prompt log and AI issues log with genuine development evidence.
>
> Retain the explicit limitation that P117-PROTO-0.1 is a simplified crew-rest ruleset rather than full FAA Part 117 compliance.
>
> Retain partial FR-CREW-03 coverage for individual replacement pilot notifications unless that functionality is genuinely implemented and verified.
>
> ## 8. Constraints
>
> - Remain on stage-4-crew-rest.
> - Preserve all Stage 1–3 functionality.
> - Do not overwrite teammates' work.
> - Use existing dependencies and architecture wherever possible.
> - Use synthetic data only.
> - Do not fabricate test results or evidence.
> - Do not commit, push, merge, or modify other branches.
>
> ## 9. Completion report
>
> Provide:
>
> 1. Final interface improvements.
> 2. Files created or modified.
> 3. Full acceptance testing results, distinguishing automated from browser verification.
> 4. Complete automated test results.
> 5. Any genuine defects discovered and corrected.
> 6. Final limitations and unresolved risks.
> 7. Screenshot evidence captured or instructions for capturing it.
> 8. Current Git status.
> 9. Confirmation of which Stage 4 checklist requirements are satisfied.
> 10. Remaining portfolio and submission tasks.
>
> Stop after Phase 4. Do not yet complete the final traceability matrix, product backlog, sprint plan, or other final portfolio sections. Those will be completed in Phase 5 after I review the application and verification results.

## Stage 4 Phase 5 development prompt

> I approve the reported completion of Stage 4 Phase 4.
>
> The current verification baseline is:
>
> - 122 passing automated tests.
> - All 73 original Stage 1–3 tests preserved.
> - 49 additional Stage 4 tests.
> - All 15 expanded acceptance checks passed against the running Flask application using Chrome and SQLite.
> - Three genuine application screenshots captured.
> - Three documented and regression-tested defect corrections.
> - All six Stage 4 application acceptance checks completed.
>
> Proceed with Phase 5: Portfolio Documentation, Traceability, Delivery Planning, and Submission Preparation.
>
> ## 1. Source and assignment review
>
> Before writing documentation, review:
>
> - The professor's final assignment instructions.
> - Assignment 1 requirements and MoSCoW prioritization.
> - Assignment 2 use cases and sequence diagrams.
> - Assignment 3 architecture, database design, architecture decision log, and traceability matrix.
> - docs/TEAM_CHECKLIST.md.
> - All current portfolio templates.
> - docs/STAGE_4_BRIEF.md.
> - docs/STAGE_4_RESULTS.md.
> - docs/DESIGN_CHANGES.md.
> - docs/PROMPT_LOG.md.
> - docs/AI_ISSUES.md.
> - The actual application source and automated tests.
>
> Treat the original assignments and final assignment instructions as authoritative for academic requirements.
>
> If any original document is unavailable, explicitly identify it and explain what cannot be verified. Do not invent original requirement wording, requirement IDs, architecture decisions, or assignment instructions.
>
> Preserve existing team formatting and contributions.
>
> ## 2. Working application — Portfolio Section 5
>
> Update only my Stage 4 contribution in portfolio/05-working-application.md.
>
> Include the three genuine screenshots already captured:
>
> - portfolio/images/stage4-scheduler-conflict.png
> - portfolio/images/stage4-replacement-review.png
> - portfolio/images/stage4-dispatcher-replacement.png
>
> Verify that each image exists and renders through the correct relative Markdown path.
>
> Provide concise descriptions explaining:
>
> - Automatic detection of Elena Marlowe's SC402 crew-rest conflict.
> - Candidate eligibility evaluation and rejection explanations.
> - Successful reassignment to Tomas Ibarra and the resulting dispatcher update.
>
> Explain what each screenshot demonstrates rather than merely describing its appearance.
>
> Do not modify other teammates' application sections.
>
> ## 3. Implementation traceability matrix — Portfolio Section 6
>
> Complete portfolio/06-traceability.md using the exact required columns and status terminology from the professor's final assignment and existing portfolio template.
>
> For each applicable requirement, document:
>
> - Original requirement ID.
> - Original requirement or accurate source-grounded summary.
> - Actual implemented feature.
> - Relevant original architecture component.
> - Corresponding prototype module or component.
> - Specific automated test, browser verification, or screenshot evidence.
> - Implementation status.
>
> Cover the entire current prototype where the template requires full-system traceability, not just Stage 4.
>
> Pay particular attention to:
>
> - FR-CREW-01: qualified, available, and legally eligible crew assignment.
> - FR-CREW-02: rest compliance, conflict warnings, and prevention of illegal assignments.
> - FR-CREW-03: coverage-gap detection, legal replacement identification, reassignment, and notification.
> - FR-CREW-04: crew schedules, briefings, check-in, and offline functionality.
> - Other original functional and nonfunctional requirements included in the traceability template.
>
> Do not claim comprehensive FAA Part 117 compliance.
>
> Do not mark FR-CREW-03 fully implemented when individual replacement-pilot notification remains unsupported.
>
> Distinguish between implemented prototype functionality and broader original system requirements.
>
> Use actual named tests and existing evidence instead of generic claims that functionality was tested.
>
> Identify Stage 5-dependent rows that must be revisited after Tijanni's implementation is merged.
>
> ## 4. Design changes and architecture decision log
>
> Review and update docs/DESIGN_CHANGES.md and the relevant portion of portfolio/06-traceability.md.
>
> Explain significant differences between the original Assignment 3 architecture and the implemented prototype, including where supported by the original documents:
>
> - Microservices versus modular Flask architecture.
> - PostgreSQL versus SQLite.
> - Distributed event messaging versus transactional in-process event handling.
> - External notification infrastructure versus simulated notifications and role-based staff alerts.
> - Production identity management versus prototype authentication.
> - External aviation or reservation systems versus synthetic local data.
> - Simplified crew-rest validation versus comprehensive production regulatory compliance.
>
> For each significant change, explain:
>
> - Original architectural decision.
> - Implemented alternative.
> - Reason for the change.
> - Benefits and tradeoffs.
> - Production implications.
> - Relevant original architecture decision ID.
>
> Preserve existing architectural decision IDs, including the applicable AD-02 and AD-04 entries.
>
> Do not fabricate architecture decision IDs or overwrite teammates' existing explanations.
>
> Coordinate diagram-related changes with the assigned diagram owner rather than unnecessarily editing their work.
>
> ## 5. Product backlog — Portfolio Section 10
>
> Complete portfolio/10-product-backlog.md with 12–15 prioritized backlog items for the full SkyConnect system.
>
> This is a full-system delivery plan, not just a list of the Stage 4 changes already implemented.
>
> Follow the professor's required backlog structure and existing template.
>
> Each item should include, where required:
>
> - Unique backlog ID.
> - Relevant requirement ID.
> - Feature or user story.
> - Priority.
> - Estimated development and testing hours.
> - Sprint assignment.
> - Dependencies or acceptance criteria where appropriate.
>
> Use the original MoSCoW requirements to inform prioritization.
>
> Include the relevant system areas:
>
> - Application foundation and database.
> - Authentication and role-based access.
> - Flight operations and disruption management.
> - Passenger notification and rebooking.
> - Crew scheduling and compliance.
> - Coverage-gap detection and replacement.
> - Relevant integration functionality.
> - Reliability and error recovery.
> - Security and testing.
> - Deployment and documentation.
>
> Distinguish prototype scope from planned production functionality.
>
> Make estimates realistic and internally consistent. Do not treat estimates as actual hours worked.
>
> ## 6. Sprint plan — Portfolio Section 11a
>
> Complete my assigned sprint-planning portion of portfolio/11-sprint-plan.md.
>
> Use four sprints of three weeks each, following the existing team template and professor's instructions.
>
> For each sprint, provide:
>
> - Sprint number and duration.
> - Sprint goal.
> - Assigned backlog items.
> - Expected deliverables.
> - Relevant dependencies.
> - Estimated development and testing effort.
> - Total estimated hours.
>
> Assign every backlog item to exactly one sprint unless the template explicitly requires a different approach.
>
> Ensure dependencies are sequenced logically.
>
> Cross-check every backlog ID and hour estimate against portfolio/10-product-backlog.md.
>
> Provide a final summary of estimated hours by sprint and total project hours so Tijanni can use the same figures for the project timeline, staffing, and budget.
>
> Where relevant, identify the professor's $100/hour labor assumption and 30% overhead for coordination with Tijanni.
>
> Do not take ownership of Tijanni's timeline, staffing, or budget sections.
>
> ## 7. Lessons learned
>
> Update only my contribution to portfolio/14-lessons-learned.md.
>
> Write two or three meaningful lines based on the actual development process.
>
> Potential themes supported by the recorded work include:
>
> - Breaking complex AI-assisted development into controlled phases.
> - Preserving a verified regression-testing baseline.
> - Finding stale-data and security edge cases through testing.
> - Revalidating business rules on the server instead of trusting the browser.
> - Recognizing the limitations of AI-generated implementation and simplified regulatory models.
>
> Use a student-appropriate professional voice.
>
> Do not fabricate personal experiences, actions, or opinions. Flag the wording for my personal review.
>
> ## 8. AI development evidence
>
> Review docs/PROMPT_LOG.md and docs/AI_ISSUES.md.
>
> Record this actual Phase 5 prompt according to existing team conventions.
>
> Ensure the three documented Stage 4 defects retain accurate descriptions of:
>
> - The observed problem.
> - Its impact.
> - How it was discovered.
> - The genuine corrective action.
> - The verification result.
>
> Do not invent corrective prompts or claim human discoveries that did not occur.
>
> Ensure the recorded AI use accurately reflects both AI-assisted planning and Codex implementation.
>
> Identify any screenshots of actual AI interactions that I still need to provide manually.
>
> ## 9. Final consistency review
>
> Cross-check my completed portfolio sections against the original assignments, final assignment instructions, actual repository, and TEAM_CHECKLIST.md.
>
> Verify:
>
> - Consistent requirement IDs.
> - Consistent architecture terminology.
> - Accurate implementation statuses.
> - Accurate test counts.
> - Valid screenshot paths.
> - Consistent backlog and sprint estimates.
> - No fabricated evidence.
> - No unsupported production-readiness claims.
> - No unnecessary duplication.
> - No overwriting teammates' contributions.
> - Clear disclosure of prototype limitations.
>
> Run the complete automated test suite again and perform Git whitespace checks.
>
> Mark only genuinely completed checklist items as complete.
>
> ## 10. Demo and submission preparation
>
> Provide a concise Stage 4 demonstration script describing:
>
> 1. Signing in as dispatch.
> 2. Delaying SC101 by 90 minutes.
> 3. Signing in as the crew scheduler.
> 4. Reviewing Elena's SC402 conflict.
> 5. Explaining the candidate eligibility results.
> 6. Assigning Tomas.
> 7. Showing the resolved conflict.
> 8. Returning to Operations to verify the new captain.
> 9. Briefly explaining transaction integrity, authorization, audit logging, and prototype limitations.
>
> Include exact instructions for safely preparing a fresh synthetic demo database without deleting an existing working database.
>
> Identify any remaining personal evidence, teammate coordination, individual peer evaluation, or final submission steps.
>
> ## 11. Constraints
>
> - Remain on stage-4-crew-rest.
> - Preserve all existing application functionality.
> - Avoid unnecessary application code changes.
> - Do not overwrite teammates' work.
> - Do not fabricate requirements, evidence, screenshots, or test results.
> - Do not complete other teammates' assigned deliverables.
> - Do not commit, push, merge, or modify other branches.
> - Identify any documentation that needs updating after Stage 5.
>
> ## 12. Completion report
>
> Return:
>
> 1. Every portfolio section completed.
> 2. Every file created or modified.
> 3. Traceability coverage and implementation status summary.
> 4. Architecture decision and design-change summary.
> 5. Completed product backlog summary.
> 6. Sprint goals and estimated hours by sprint.
> 7. Total estimated project hours.
> 8. Confirmation that all screenshot paths work.
> 9. Final automated test results.
> 10. Any missing source documents or unresolved issues.
> 11. Items requiring my personal review.
> 12. Items requiring teammate coordination.
> 13. Stage 4 demonstration instructions.
> 14. Current Git status.
> 15. Final checklist of my remaining responsibilities.
>
> Stop after Phase 5 and wait for my approval before performing any Git commit, push, pull request, or merge.

## Stage 1 review prompt

> Review the Stage 1 foundation of the SkyConnect prototype against this specification and close any gap you find.
>
> Specification
> - Stack: Python 3.9+, Flask, SQLite. Runs locally with no other services, starts with one command, and uses synthetic data only.
> - Database: implements the Assignment 3 logical model (Passenger, Flight, Booking_Reference, Rebooking, Crew_Member, Crew_Assignment, Operational_Event, Audit_Log) plus what a runnable prototype needs (accounts, sessions, a seat-inventory stand-in for the reservation system, notifications, staff alerts).
> - Integrity enforced by the database itself: foreign keys on; a flight cannot be oversold; a rebooking cannot be marked confirmed without a reservation-system confirmation; the audit log is append-only; every timestamp is UTC in one fixed format; version columns for optimistic locking on flight, booking and assignment.
> - Transactions: one helper that makes a block all-or-nothing, used for every multi-row change.
> - Seed data: deterministic and relative to "now"; one flight to delay (SC101) with alternatives that are roomy, nearly full and full; passengers in all four supported languages; a crew roster in which a delay over 30 minutes creates exactly one rest conflict with exactly one legal replacement.
> - A public flight status board and a health check.
>
> For each line, state whether the code meets it, the file and function that does, and the test that proves it. Where there is no test, add one. Where the code falls short, fix it on a branch and explain the change. Do not weaken or delete an existing test. Finish with the pytest summary line.

## Stage 2 review prompt

> Review Stage 2 (sign-in, sessions and role-based access) against this specification and close any gap you find. Requirements: NFR-SEC-03, FR-SCH-01, FR-PAX-01, and Assignment 3 decision AD-07 (identity and role-based access at the gateway).
>
> Specification
> - Three roles: passenger, dispatcher, crew scheduler. Each lands on its own workspace. Every protected route declares its allowed roles; nothing is reachable by default.
> - Passwords are stored only as salted hashes. A wrong password, an unknown account and a locked account all get one generic message, with equal work done in each case.
> - Five consecutive failures lock the account for 5 minutes; a success clears the count.
> - Sessions are held on the server: the cookie carries only a random key, the database stores its hash, sign-out and a 30-minute idle timeout end the session, and the cookie is HttpOnly and SameSite.
> - A CSRF token is required on every state-changing request; a missing, wrong or malformed token is refused with a 400, never a server error.
> - A passenger can read only their own bookings; someone else's booking is indistinguishable from one that does not exist.
> - Every sign-in, sign-out, lockout and refusal is written to the append-only audit log, never including a password or session key.
> - Security headers on every response; signed-in pages are not cached; error pages show no internals; redirects after sign-in stay on this site.
>
> For each line, give the threat it addresses, the file and function that implements it, and the test that proves it. Add a test wherever one is missing, fix anything that falls short, and record each real problem in docs/AI_ISSUES.md as Problem / Why it mattered / Corrective action / Result. Do not weaken or delete an existing test. Finish with the pytest summary line.
