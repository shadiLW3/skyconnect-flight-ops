# Stage 4 demo and handoff

## Prepare a fresh synthetic database

From the repository root, use the Python environment set up in the README. Run the following in a terminal on macOS or Linux. It creates a new temporary directory, seeds a database there on first run, and starts a loopback-only server. The default workspace database and session key are outside this run.

```sh
SKYCONNECT_DEMO_DIR=$(mktemp -d "${TMPDIR:-/tmp}/skyconnect-stage4-demo.XXXXXXXX") &&
.venv/bin/python - "$SKYCONNECT_DEMO_DIR/skyconnect.sqlite3" <<'PY'
from pathlib import Path
import secrets
import sys

from app import create_app

database = Path(sys.argv[1])
if database.exists():
    raise SystemExit("The demo path already has a database. Create a new temporary directory.")

app = create_app({
    "DATABASE": str(database),
    "SECRET_KEY": secrets.token_hex(32),
    "SESSION_COOKIE_SECURE": False,
    "RESERVATION_MODE": "available",
    "NOTIFICATION_FAILED_CHANNELS": frozenset(),
})
print(f"Demo database: {database}", flush=True)
app.run(host="127.0.0.1", port=8001, debug=False)
PY
```

Open <http://127.0.0.1:8001>. Use a separate browser profile or private window for the scheduler session. Stop the local server with `Ctrl+C`. Run the block again before each rehearsal to seed a new schedule. Displayed duty times are UTC and reassignment closes at the target duty’s report time. [Setup and synthetic accounts](../README.md)

## Demonstration script

1. Sign in as `dispatch@skyconnect.test` using the synthetic dispatcher password in `app/seed.py`. Open **Operations**.
2. In the SC101 row, open **Update SC101**, enter **90** minutes and reason **Weather**, and select **Delay flight**. Point out the revised departure and the local passenger notification result.
3. In the separate scheduler session, sign in as `crew@skyconnect.test` using the synthetic scheduler password.
4. In **Crew roster**, show Elena Marlowe’s SC402 captain conflict. Compare **9 hours actual** with **10 hours required** and open **Review replacements**.
5. Show Tomas Ibarra as the only selectable pilot. Priya Nand has 4 hours of rest after SC212, Marcus Oyelaran is rated on the A220 while SC402 requires the E175, and Hannah Lindqvist is on leave.
6. Select Tomas and choose **Confirm replacement** as the scheduler.
7. Show the confirmation, the empty open-conflicts list, and Tomas as **Legal** on the SC402 assignment.
8. Reload **Operations** in the dispatcher session and point to **Capt. Tomas Ibarra** in the SC402 crew column. Elena still appears on SC101.
9. Explain that confirmation revalidates eligibility and updates the old assignment, replacement, and alerts in one SQLite transaction. The correlated event and audit record preserve who acted, when, why, and which assignments changed. The scheduler role and CSRF checks guard confirmation. Refer to the recorded refusal, rollback test, and the stale-duty regression when discussing errors and AI corrections. `P117-PROTO-0.1` applies a simplified estimated-duty rest check. Individual replacement notification is partial FR-CREW-03 coverage.

Use the verified matrix to connect steps 4–8 to FR-CREW-01/02/03. For an authorization demonstration, open the scheduler review URL from step 4 in the signed-in dispatcher session. The app shows a `403` refusal. [Traceability](../portfolio/06-traceability.md) · [Browser and SQLite verification](STAGE_4_RESULTS.md) · [AI issue and correction](AI_ISSUES.md#5-a-previously-saved-delay-could-leave-stale-crew-duty-times-stage-4)
