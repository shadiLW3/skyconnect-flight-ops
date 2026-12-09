# Stage 5 demo and handoff
1. Start a fresh synthetic database using the Stage 4 demo setup. Run full pytest suite.
2. Demonstrate valid login for all roles and five failed logins on a disposable account.
3. Submit invalid delays and blank reason; verify database unchanged.
4. Delay SC101 by 90 minutes for Weather; show notification, Spanish notice and Lucia rebooking to SC103 with boarding pass.
5. Show seat counts and atomic rollback test output.
6. Demonstrate passenger access refusal and corresponding audit records.
7. Demonstrate reservation outage pending state and notification/database error handling on isolated fixtures.
8. Show 58-passenger measured notification test and full regression results.
9. Capture screenshots and add prompt/result under Screenshots in existing portfolio/07-ai-development-process.md (append, do not overwrite). Record actual AI issues in docs/AI_ISSUES.md.
10. Open PR, request review, merge after approval and green checks.
