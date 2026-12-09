# 1. Executive summary

SkyConnect’s dispatch, crew, gate, baggage and reservation teams work from separate systems. When a flight is disrupted, passengers receive late information and operations teams have to coordinate recovery by hand.

Team Rocket’s local prototype uses synthetic data, SQLite and role-specific workspaces for dispatchers, passengers and crew schedulers. The passenger workflow takes a dispatch delay or cancellation through notification, seat selection, reservation confirmation and boarding pass issuance. The crew rest-conflict and replacement workflow is the next implementation stage.

The requirements come from Assignment 1, and the recovery paths follow Assignment 2’s notification and self-service rebooking use cases. The prototype retains Assignment 3’s layered architecture, relational rules and reservation adapter. Section 6 records the changes needed to run the design locally.

The team used AI prompts to build the application in stages. The prompt log connects each prompt to its output, while tests and the issue log record what the team checked and corrected.

Sections 11 and 12 contain the team’s three-week sprint plan and delivery cost estimate. The sprint count and total budget will be carried over from the team’s approved estimates.
