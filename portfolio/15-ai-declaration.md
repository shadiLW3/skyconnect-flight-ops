# 15. AI development declaration

Owner: Shadi · Required by the brief · Filled in through stage 2; add a row or extend the entries as each later stage is merged

AI use was permitted and expected for this assignment. This table lists every AI tool used, what it produced, where it fell short, and how the team checked it.

| AI Tool | How It Was Used | Major Output | Limitation/Problem | How We Verified It |
|---|---|---|---|---|
| Claude (Fable 5.2, in claude.ai) | Read Assignments 1-3 and the final brief; generated the application stage by stage from our prompts; wrote the automated tests; drafted the supporting documents | Stages 1-2 of the prototype: database schema (13 tables) and synthetic demo data; sign-in, sessions and role-based access; the flight status board and the three role workspaces; 67 automated tests; README, design-change table, prompt log | Three problems so far, all recorded in `docs/AI_ISSUES.md`: a test that could pass for the wrong reason; sign-out that did not end the session on the server; an error page after signing out of an expired session | Automated test suite run after every change; the app run locally and each role exercised in a browser; generated code and tests read against the Assignment 3 design; each later stage is run and checked by its owner before it is merged |
| Claude (Fable 5.2, working in the Chrome browser) | Created the private GitHub repository and sent the collaborator invitations | Repository `shadiLW3/skyconnect-flight-ops` | Could not complete GitHub's e-mail identity check; one typing error in the repository description | Shadi completed the identity check himself; repository page, collaborator list and description checked afterwards |

*Add a row for any other AI tool a team member uses (for example to build their own stage or draft a portfolio part).*
