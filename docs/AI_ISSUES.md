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

## 5. A previously saved delay could leave stale crew duty times (stage 4)

**Problem.** The first crew-rest implementation shifted only the flight in the current request. A delay saved in Stage 3 already had revised flight estimates, but its crew duties still used the original times. Repeating that delay returned before the crew check, and delaying the following flight checked rest against the stale release. Codex reproduced both paths in regression cases that first saved the delay with crew reconciliation disabled to reproduce Stage 3 data.

**Why it mattered.** Two regression cases reproduced a missed SC402 conflict. The recheck saw 10 hours 30 minutes of rest when the saved SC101 delay left 9 hours, and it saw 10 hours 45 minutes when a subsequent SC402 delay left 9 hours 15 minutes.

**Corrective action.** Align delayed duties in each affected pilot’s roster with their stored flight estimates before evaluating rest. On an exact replay, run the crew check with the original flight event and keep the Stage 3 passenger-delivery guard in place.

**Result.** Both cases passed after the correction. The replay kept one flight event and the original 58 passenger notices, and both cases produced the expected SC402 conflict.

## 6. A malformed CSRF token returned a server error (stage 4)

**Problem.** A replacement confirmation with a non-ASCII form token reached the existing string comparison in the global CSRF check and raised `TypeError`. Codex observed the `500` in a focused test of malformed tokens on the confirmation route.

**Why it mattered.** The confirmation made no roster change, but a malformed request received a server error instead of the standard bad-request response.

**Corrective action.** Reject non-ASCII tokens before calling the constant-time comparison. Keep the same token and error-handler infrastructure.

**Result.** The protected confirmation test now verifies `400` for missing, incorrect ASCII, and non-ASCII tokens. The original assignment remains active after each refusal.

## 7. A reordered duty produced an inaccurate rejection reason (stage 4)

**Problem.** The first eligibility checker said a pilot would already be on the proposed duty when reporting for the next scheduled flight. With a long enough delay, the next flight’s entire duty could finish before the proposed duty began. Codex reproduced the misleading message with a test that moved the proposed duty past the following scheduled duty.

**Why it mattered.** The pilot still failed the rest check in scheduled duty order, but the message incorrectly implied the duty intervals overlapped.

**Corrective action.** Describe the report time falling before the proposed release. Reserve the overlap reason for duty intervals that intersect.

**Result.** The reordered-duty test now expects the timing explanation only. A separate test continues to verify the overlap explanation when the duty intervals intersect.

### Stage 4 acceptance recheck

The 122-test Phase 4 suite reran the regression checks for issues 5–7. The separate Chrome acceptance run verified the revised-delay workflow, the refusal of a manipulated candidate choice, the successful replacement, and the audit records. The Phase 4 review found no additional AI defect to record. [Stage 4 verification](STAGE_4_RESULTS.md)

## 8. The append-only audit log could be overwritten (stage 1, found in the stage 1 review)

**Problem.** The audit table had triggers refusing every UPDATE and DELETE, and a test proving both. But SQLite's `INSERT OR REPLACE` resolves a key conflict by deleting the existing row without firing the DELETE trigger. One statement naming an existing `audit_id` replaced that audit record with new content. The review reproduced it on a seeded database: the first audit row's action became `TAMPERED`.

**Why it mattered.** The audit log is the evidence for every override, refusal and sign-in (FR-RPT-04, NFR-SEC-03), and the portfolio states that it cannot be edited. The existing test passed because it only tried the two statements the triggers were written for.

**Corrective action.** Claude, checking the specification line "the audit log is append-only" against statements other than the two already tested. A third trigger now refuses any INSERT that names an `audit_id` already in use, and every connection the app opens also turns on recursive triggers so a REPLACE fires the DELETE trigger as a second layer. A regression test attempts the overwrite two ways through a plain `sqlite3` connection, to show the rule lives in the database and not in an app setting.

**Result.** Both overwrite attempts are refused with "audit_log is append-only", the original row is unchanged, and ordinary inserts still work. Dropping the table or its triggers is still possible for anyone who can run arbitrary SQL against the file; in production the application's database role would not hold that right.

## 9. The one-format rule for timestamps covered 6 of 28 columns and accepted impossible values (stage 1, found in the stage 1 review)

**Problem.** The schema comment said every timestamp is stored in one UTC format and that the database rejects anything else. Only six columns (the four flight times and the two crew duty times) had a check, so the other 22, including every `created_at`, the session times, the event times and the audit time, accepted any text. The check itself only matched the shape `____-__-__T__:__:__Z`, so `abcd-ef-ghTij:kl:mnZ` and `2026-13-45T99:99:99Z` were accepted too.

**Why it mattered.** Crew-rest gaps, the 90-second notification measure, session expiry, lockout and event ordering all compare these values as text, which is only correct if every one of them is a real instant in the one format. A single badly formatted value would sort wrongly without any error.

**Corrective action.** Found by Claude counting the checks against the columns. All 28 timestamp columns now carry a named CHECK that accepts a value only if SQLite's own `strftime()` reproduces it exactly. The first version of that fix was itself incomplete: the review's list of bad values showed that SQLite's parser accepts `24:00:00` and a signed year, so two further terms (hour below 24, length exactly 20) were added. A test tries sixteen malformed values against every column and requires that column's own named constraint to be the one that refuses it; another test fails if a timestamp column is ever added without being listed.

**Result.** 28 of 28 columns enforce the format. The existing application code already wrote the correct format everywhere, so no stored behaviour changed and the earlier 122 tests pass unmodified. The schema version moved to 3, so an older database file is reported with the instruction to run `python manage.py reset-db`.

## 10. Five accounts shared one salt and one stored hash (stage 2, found in the stage 2 review, security weakness)

**Problem.** The seed script hashed the passenger demo password once and wrote that single value into all five passenger accounts, to save a second of start-up time. The existing test only checked that each stored value looked like a hash.

**Why it mattered.** A salt exists so that two accounts with the same password do not share a stored hash. With one shared value, anyone who read the database could see that the five accounts had the same password, and cracking one would have cracked all five.

**Corrective action.** Claude, checking the line "passwords are stored only as salted hashes" by comparing the stored values with each other. Each account is now hashed separately, so each has its own random salt.

**Result.** `test_every_account_has_its_own_salt_and_hash` requires seven distinct hashes and seven distinct salts at the configured strength. Seeding takes about one second longer.

## 11. Forged requests and idle timeouts left no audit record, and the first fix broke an earlier one (stage 2, found in the stage 2 review)

**Problem.** A request refused for a missing or wrong anti-forgery token returned a 400 and nothing else, and a session ended by the 30-minute idle limit was marked on the session row only. Neither reached the audit log, although the specification says every sign-out and every refusal does. Claude's first fix moved the caller-identification step ahead of the token check so the record could name the user. That reintroduced problem 3: a session that had just timed out was cleared before its token was checked, so pressing Sign out after a timeout showed an error page again.

**Why it mattered.** A burst of forged requests against one user is exactly what a reviewer looks for after an incident, and it was invisible. The regression would have put back a bug the team had already fixed and demonstrated.

**Corrective action.** The regression was caught immediately by the existing test `test_signing_out_after_the_session_expired_does_not_lead_to_an_error_page`, which was left unchanged. The order of the request checks went back to what it was, and the token check now looks up the session's owner itself for the record. The record holds the path, the method and whether a token was sent, never the token. An idle timeout now writes `SESSION_EXPIRED` in the same transaction that ends the session.

**Result.** 55 forged requests (five routes, eleven kinds of bad token) each give a 400, one `CSRF_REJECTED` record and no change to any business table. A test reads the entire audit trail after one of every security event and finds no password, session key, key hash or token in it.

## 12. The server announced its software and version in every response (stage 2, found in the stage 2 review, security weakness)

**Problem.** The existing test "error pages show no internals" read the page body through the test client and passed. The real server started by `python run.py` added `Server: Werkzeug/3.1.9 Python/3.13.18` to every response, which the test client never produces.

**Why it mattered.** Exact framework and interpreter versions tell an attacker which published vulnerabilities to try. The test could not have caught it, because it never spoke to a real server.

**Corrective action.** Claude started the real server and read the raw response headers. `run.py` now serves with a request handler that reports only `SkyConnect`.

**Result.** `test_the_running_server_does_not_announce_its_software` starts a listening server on a free port, makes a real HTTP request and requires that no header mentions Werkzeug, Python or Flask. Over HTTPS the app now also sends `Strict-Transport-Security`.

## 13. "Nothing is reachable by default" was only a test, not a rule (stage 2, found in the stage 2 review)

**Problem.** Each protected view named its roles with a decorator, and a test listed any route without one. Nothing in the running application refused such a route: a view added without a decorator would have been public until someone ran the tests.

**Why it mattered.** Stages 3 and 4 were added by other people with another tool. Access control that depends on every author remembering a decorator fails open; the specification asks for the opposite.

**Corrective action.** A request hook now refuses any route that is not on the short public list and carries no access rule: a signed-out visitor is sent to sign in, and a signed-in user gets a 403 that is audited.

**Result.** A test registers an undecorated route at run time and confirms it is closed to a visitor and to all three roles, by GET and by POST, and that its code never runs. A second test builds the whole access matrix from the route table (every protected route, every role, plus signed-out) so routes added later are covered without editing the test.

## 14. The delay field accepted values that were not plain numbers, and every mistake got one message (stage 3 code, found in stage 5, missing validation)

**Problem.** The delay form read the minutes with Python's `int()`. That accepts more than the form's number box does: `9_0` is read as 90, `+90` as 90, and digits from other scripts such as `４５` as 45. Whatever was wrong with a submission, the dispatcher saw the same sentence: "Enter a reason and, for a delay, 1–1440 minutes after scheduled departure."

**Why it mattered.** One accepted delay notifies 58 passengers, marks their bookings disrupted and moves crew duty times. The server has to accept exactly what the form says it accepts, because the browser's own checks can be switched off. A single catch-all message also does not tell a dispatcher under time pressure which field to fix.

**Corrective action.** The stage 5 brief asked for server-side validation of every form with specific messages. Claude noticed the `int()` call while reading the form handler against the brief's wording ("integer delay 1–1440 minutes") and confirmed it by running `int()` on those values. A small validation module now accepts only plain digits, and each field has its own check and message; all problems on a form are reported together.

**Result.** T04 submits -10, 0, 1441, letters, a decimal, a formula, `+90`, `9_0` and `４５`, plus blank, over-long and multi-line reasons and an unknown action. Each is refused with its own message and no table changes. Putting `int()` back makes the test fail. The existing stage 3 test for an invalid delay passes unchanged.

## 15. A refused request with an altered id left no record (stages 3 and 4 code, found in stage 5)

**Problem.** Posting the delay form to a flight id that did not exist returned a plain "not found". Submitting a rebooking with a flight that was never offered (another route, the same flight, an id that is not an id) returned a generic message. A booking that was not eligible was refused silently. None of these wrote an audit record.

**Why it mattered.** An id in a form or an address can only differ from what the page offered if someone changed it. Those are the refusals a security review most wants to see, and the brief requires them to be audited.

**Corrective action.** Each refusal now writes a record next to the success action it mirrors: `FLIGHT_CHANGE_REFUSED` and `REBOOKING_REFUSED`, alongside stage 4's existing `CREW_REASSIGNMENT_DENIED`. The record holds who, which flight or booking, and a reason code. It never holds what was typed. The choice of flight or pilot must be exactly one well-formed id before it is looked up.

**Result.** T04 and T06 check that every altered flight, booking-choice and pilot id is refused with a friendly message, changes nothing and leaves one audit record with the expected reason.

## 16. The first draft of the interface redesign broke three things while every page looked right (UI/UX)

**Problem.** Claude's first pass at the redesign looked correct in the screenshots but broke three things. The notice icons were embedded as `data:` images, which the app's own content security policy blocks, so the browser silently dropped them. The public board split the departure into "14:30" and "09 Dec", and the dashboard wrapped the flight number and the "Capt." label in new markup; two existing tests that check what people actually read failed (the full departure time on the board, and "Capt. Tomas Ibarra" in the SC402 row). And a cancelled flight's released crew appeared in red as "No captain" and "No first officer".

**Why it mattered.** Each of the three would have reached the demo unnoticed by eye. Missing icons only show as gaps. The two tests guard text a dispatcher or passenger relies on. The red crew warning on a cancelled flight is a false alarm on the dispatcher's main screen.

**Corrective action.** The redesign was checked page by page: the full test suite after each page, then a browser run through 30 page states at desktop and phone width that records console errors, blocked resources and anything wider than the screen. The icons are now files served by the app, the board and dashboard keep the text the tests check, and a cancelled flight shows "Crew released". No test was changed.

**Result.** 327 passed on Python 3.9 and 3.13. The browser run reports no console errors and no sideways scrolling on a phone, every page parses as valid HTML with every input labelled, and every text colour pair checked meets the 4.5:1 contrast minimum.

