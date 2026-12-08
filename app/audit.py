"""Append-only audit trail (Assignment 3: every change and override is audited).

The audit_log table refuses UPDATE and DELETE at the database level, so a
record written here cannot be altered afterwards from the application.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Mapping, Optional

from .db import now_ts


def record(
    conn: sqlite3.Connection,
    action: str,
    entity_type: str,
    outcome: str,
    actor: Optional[Mapping[str, Any]] = None,
    entity_id: Optional[str] = None,
    detail: Optional[dict] = None,
    correlation_id: Optional[str] = None,
) -> None:
    """Write one audit record on ``conn``.

    Called inside ``db.transaction`` it commits or rolls back with the change
    it describes. ``actor`` is an app_user row, or None when nobody is signed
    in. Never put a password or other secret in ``detail``.
    """
    conn.execute(
        "INSERT INTO audit_log (actor_user_id, actor_label, action, entity_type, entity_id,"
        " outcome, detail, correlation_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            actor["user_id"] if actor is not None else None,
            actor["email"] if actor is not None else "anonymous",
            action,
            entity_type,
            entity_id,
            outcome,
            json.dumps(detail or {}, sort_keys=True),
            correlation_id,
            now_ts(),
        ),
    )
