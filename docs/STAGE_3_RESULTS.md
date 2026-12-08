# Stage 3 verification

Command: `python -m pytest -q -s`. Result: **73 passed** (67 existing tests and six Stage 3 tests).

| Team acceptance check | Observed result | Outcome |
|---|---|---|
| Delay SC101 by 90 minutes for Weather | Dispatch and the public board show Delayed and the revised departure. | Pass |
| Notify Lucia in Spanish within 90 seconds | Her inbox shows the weather reason in Spanish. All 58 simulated deliveries were recorded within the same stored UTC second as the disruption. | Pass |
| Offer current alternatives | SC103 shows 35 seats, SC105 shows one seat, and SC107 is absent from the choices. | Pass |
| Move Lucia to SC103 | The portal shows SC103, a reservation confirmation and a boarding pass. SC101 and SC103 show 57 / 76 and 42 / 76 respectively. | Pass |
| Stale offer for the last SC105 seat | Avery takes the last seat. Rafael gets fresh options and his existing booking stays on SC101. | Pass |
| Unavailable or ambiguous reservation adapter | One pending record retains its idempotency key. The original booking stays in place. After simulated recovery, the same request confirms once. | Pass |
| Unaffected passenger on SC210 | Jordan sees no SC101 notice or rebooking offer. | Pass |

Additional checks cover cancellation, push fallback, total delivery failure, invalid delay input, cross-account refusal and transaction rollback when a booking write fails. Screenshots in portfolio section 5 come from a separate execution of the same Flask pages against a seeded database. Delivery timing measures local processing with one-second storage precision.
