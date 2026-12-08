# Prompt log

Final brief, Part 5: the significant prompts used to build the application. Prompts are recorded as they were sent. The brief asks for roughly 8-12 of these in the portfolio plus 3-5 screenshots of the prompt-to-code process, so take a screenshot of the chat at each stage.

| # | Prompt | AI tool | Purpose | Result / change |
|---|---|---|---|---|
| 1 | *(Assignments 1-3, the Assignment 3 diagrams, the Assignment 3 brief and the final brief attached)* "here is all this", followed by "honestly if you can get it all done let me know if you need creative input lmk" | Claude (Fable 5.2, claude.ai) | Initial application setup and database generation | Claude read all six documents and proposed building in stages. Stage 1 delivered: Flask project, SQLite schema with 12 tables following the Assignment 3 logical model, synthetic seed scenario (8 flights, 413 passengers, 18 pilots, 7 sign-in accounts), public flight status board, health check, 19 passing tests |
| 2 | "whatr do the specifications say" *(about the proposed workflow and stack)*, then "do sql lite" | Claude (Fable 5.2, claude.ai) | Check the proposed stack against the brief and Assignment 3 before building on it | Claude reported that the brief fixes no stack and that SQLite is the one visible departure from the Assignment 3 database choice. Team chose SQLite; recorded as change 1 in `DESIGN_CHANGES.md` |
| 3 | "also if you could make a repo and add there guys to it" *(GitHub usernames supplied)* | Claude (Fable 5.2, claude.ai) | Source control and team access | See the repository history |
