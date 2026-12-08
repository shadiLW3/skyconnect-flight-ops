# Problems found in AI-generated output

Final brief, Part 7: at least three meaningful problems, each as Problem → Why It Mattered → Corrective Prompt/Action → Result. Only problems that actually occurred are recorded here. Add to this as the team reviews and tests each stage.

## 1. A test that could pass for the wrong reason (stage 1)

**Problem.** The first version of `test_timestamps_must_use_the_one_utc_format` tried to prove that the database rejects a badly formatted timestamp by writing the literal value `2026-12-07 19:30` into a flight's estimated departure. The flight table has several rules on that column (format, departure before arrival, delayed flights need a later estimate). Depending on the date the test ran, a different rule could have rejected the value, and the test would still have passed even if the format rule were missing.

**Why it mattered.** Every time comparison in the system (crew rest gaps, the 90-second notification target, event ordering) relies on timestamps being stored in one fixed format. A test that claims to protect that rule but does not isolate it gives false confidence, which is worse than having no test.

**Corrective action.** Claude caught this on review before the stage was delivered and rewrote the test to write the flight's existing departure time with one character changed (a space instead of `T`). That value satisfies every other rule, so the format check is the only thing that can reject it.

**Result.** The test now fails only if the format rule is removed. Suite: 19 passed.
