"""Write operational events on the caller's transaction."""
import json

from .db import new_id, now_ts


def record_event(conn, kind, service, entity, entity_id, version, payload, correlation):
    event_id, at = new_id(), now_ts()
    conn.execute(
        """INSERT INTO operational_event
           (event_id, event_type, source_service, aggregate_type, aggregate_id,
            aggregate_version, correlation_id, payload, occurred_at, ingested_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (event_id, kind, service, entity, entity_id, version, correlation,
         json.dumps(payload), at, at),
    )
    return event_id
