"""Public flight status board and health check (FR-PAX-01, read side)."""
from __future__ import annotations

import sqlite3

from flask import Blueprint, jsonify, render_template

from .db import get_db, now_ts

bp = Blueprint("board", __name__)


@bp.get("/")
def flight_board():
    flights = get_db().execute(
        """
        SELECT f.flight_number, f.origin, f.destination,
               f.scheduled_departure, f.estimated_departure,
               f.gate, f.flight_status, f.delay_reason,
               i.seats_total - i.seats_sold AS seats_available
        FROM flight AS f
        JOIN ext_seat_inventory AS i ON i.flight_id = f.flight_id
        ORDER BY f.scheduled_departure, f.flight_number
        """
    ).fetchall()
    return render_template("board.html", flights=flights, updated=now_ts())


@bp.get("/health")
def health():
    try:
        get_db().execute("SELECT 1 FROM flight LIMIT 1").fetchone()
    except sqlite3.Error:
        return jsonify(status="degraded", database="unavailable"), 503
    return jsonify(status="ok", database="ok")
