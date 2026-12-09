# Problems found in AI-generated output

Final brief, Part 7: at least three meaningful problems, each as Problem → Why It Mattered → Corrective Prompt/Action → Result. Only problems that actually occurred are recorded here. Add to this as the team reviews and tests each stage.

## 1. A test that could pass for the wrong reason (stage 1)

**Problem.** The first version of `test_timestamps_must_use_the_one_utc_format` tried to prove that the database rejects a badly formatted timestamp by writing the literal value `2026-12-07 19:30` into a flight's estimated departure. The flight table has several rules on that column (format, departure before arrival, delayed flights need a later estimate). Depending on the date the test ran, a different rule could have rejected the value, and the test would still have passed even if the format rule were missing.

**Why it mattered.** Every time comparison in the system (crew rest gaps, the 90-second notification target, event ordering) relies on timestamps being stored in one fixed format. A test that claims to protect that rule but does not isolate it gives false confidence, which is worse than having no test.

**Corrective action.** Claude caught this on review before the stage was delivered and rewrote the test to write the flight's existing departure time with one character changed (a space instead of `T`). That value satisfies every other rule, so the format check is the only thing that can reject it.

**Result.** The test now fails only if the format rule is removed. Suite: 19 passed.

## 2. Signing out did not end the session on the server (stage 2, security weakness)

**Problem.** The first version of sign-in kept the whole session inside the signed browser cookie (user id plus a last-seen time). Signing out only told the browser to forget the cookie. Nothing on the server changed, so a copy of that cookie taken before sign-out (from a shared computer, a browser backup, a proxy log) would still be accepted for up to 30 minutes.

**Why it mattered.** It contradicted the design note that already said the prototype uses server-side sessions, and it is exactly the case sign-out exists for: a gate agent or dispatcher walking away from a shared console. The original tests all passed, because they only checked that the browser's own cookie stopped working.

**Corrective action.** Claude found this while reviewing its own output against `DESIGN_CHANGES.md`. Sessions moved to a `user_session` table: the cookie now carries only a random key, the table stores its SHA-256, and signing out or timing out marks the row as ended. A new test saves the cookie, signs out, replays the saved cookie and expects to be refused.

**Result.** A replayed cookie is rejected after sign-out and after the idle timeout, and the database never holds a value that could be used as a cookie. This changed the schema (13 tables), so the app now stamps a schema version into the database file and tells you to run `python manage.py reset-db` if the file is from an older version.

## 3. Sign-out after a timeout led to an error page (stage 2, poor error handling)

**Problem.** If a session had already expired and the user clicked "Sign out", the app sent them to the sign-in page with a note to return to `/logout` afterwards. Signing in again then requested `/logout` as a normal page view, which that address does not allow, and the user landed on "Error 405".

**Why it mattered.** It is a dead end on the most ordinary path there is (come back after lunch, click sign out, sign in again), and a 405 page in a live demo looks like the app is broken.

**Corrective action.** Found by Claude tracing what happens when the sign-in redirect is applied to a form submission instead of a page view. The redirect now remembers where to return only for page views; a form submission from a signed-out user just goes to the sign-in page. A regression test reproduces the sequence.

**Result.** Expired session, sign out, sign in again now lands on the user's own workspace.

## 4. A pending reservation lacked a recorded cause (stage 3)

**Problem.** The first Stage 3 implementation saved a PENDING rebooking when the adapter could not return a definitive answer, but it left the reason empty and recorded no audit entry for the transition.

**Why it mattered.** A support reviewer could see an open request without knowing why the original booking and seat counts had been preserved.

**Corrective action.** Record the unresolved adapter outcome on the existing attempt and add an audit entry keyed to that attempt. Reuse the same attempt and key when the passenger checks its status again.

**Result.** The outage and ambiguous-response regression check verified that retries left the booking unchanged and produced one confirmation after recovery. The pending attempt records its cause during the unresolved period.
