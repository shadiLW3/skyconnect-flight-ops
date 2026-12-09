# 9. AI problems discovered and corrected

Fifteen problems in AI-generated output are recorded in `docs/AI_ISSUES.md`, each one found by a person or a review prompt reading, running or testing the code. These five are the most significant. The number in brackets is the entry in that file.

## 1. Signing out did not end the session (security weakness) [2]

- **Problem.** Claude's first sign-in code kept the whole session inside the browser cookie. Signing out only told the browser to forget it.
- **Why it mattered.** A copy of the cookie taken from a shared console before sign-out still worked for up to 30 minutes. Every test passed, because the tests only checked the browser's own cookie.
- **Corrective action.** Found by reading the code against our own design notes, which said sessions were held on the server. Sessions moved to a database table: the cookie carries a random key, the table stores its hash, and sign-out or a timeout ends the row.
- **Result.** A new test saves the cookie, signs out, replays the saved copy and is refused.

## 2. A saved delay left stale crew duty times and hid a real rest conflict (incorrect business logic) [5]

- **Problem.** The first crew-rest code from ChatGPT (Codex) moved duty times only for the flight in the current request. A delay already saved by stage 3 kept its old duty times.
- **Why it mattered.** The check saw 10 h 30 min of rest when the true figure was 9 h, below the 10-hour minimum, so an illegal assignment showed as legal.
- **Corrective action.** Mikey's phase prompt asked for regression cases built from stage 3 data. The fix aligns every affected pilot's duties with the stored flight estimates before rest is checked.
- **Result.** Both regression cases now raise the SC402 conflict, with one flight event and the original 58 notices.

## 3. The "append-only" audit log could be overwritten (incorrect database rule) [8]

- **Problem.** The audit table refused UPDATE and DELETE, and a test proved it. One `INSERT OR REPLACE` naming an existing record still replaced it, because SQLite does not fire the DELETE trigger for a replace.
- **Why it mattered.** The audit log is the evidence for every refusal and override (FR-RPT-04), and the portfolio said it could not be edited.
- **Corrective prompt.** The stage 1 review prompt: check each line of the specification, name the test that proves it, and add one where there is none.
- **Result.** A third trigger refuses the overwrite. A test attempts it two ways through a plain database connection and the original record survives.

## 4. The delay field accepted values that were not plain numbers (missing validation) [14, 15]

- **Problem.** The delay form was checked with Python's `int()`, which reads `9_0`, `+90` and digits from other scripts as numbers. Every mistake got the same catch-all message, and a request with an altered flight id left no record.
- **Why it mattered.** One submitted delay notifies 58 passengers and moves crew duty times. The server must accept only what the form says it accepts, and tell the dispatcher which field was wrong.
- **Corrective action.** The stage 5 brief required server-side validation of every form. Each field now has its own check and message, and every refusal is audited with a reason code and never the typed value.
- **Result.** T04: 33 invalid submissions are each refused with the right message and no data changed. Loosening the number check again makes the test fail.

## 5. The server announced its software and version (security weakness the tests could not see) [12]

- **Problem.** The test "error pages show no internals" passed. The running server still sent `Server: Werkzeug/3.1.9 Python/3.13.18` with every response.
- **Why it mattered.** Exact versions tell an attacker which published vulnerabilities to try. The test used a test client that never produces that header.
- **Corrective prompt.** The stage 2 review prompt asked for the threat behind each line and the test that proves it. Claude started the real server and read the raw response.
- **Result.** The server now reports only `SkyConnect`. A test starts a listening server, makes a real request and checks every header.

**What this taught us.** Three of the five passed their original tests. The problems were found by checking the code against something independent of it: the design notes, data from an earlier stage, a written specification, or the real server.
