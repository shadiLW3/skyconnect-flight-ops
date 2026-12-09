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

