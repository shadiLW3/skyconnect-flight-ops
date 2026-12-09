"""Database access: one SQLite file, explicit transactions, UTC timestamps."""
from __future__ import annotations

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app, g

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Bump whenever schema.sql changes shape. The number is stamped into every
# database file, so an old file is detected instead of failing mid-request.
SCHEMA_VERSION = 3


class SchemaMismatch(RuntimeError):
    """The database file was created by a different version of the schema."""

# The single timestamp format stored anywhere in the database. Fixed width
# and always UTC, so comparing two stored strings compares the two instants.
TS_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def to_ts(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(TS_FORMAT)


def from_ts(text: str) -> datetime:
    return datetime.strptime(text, TS_FORMAT).replace(tzinfo=timezone.utc)


def now_ts() -> str:
    return to_ts(utc_now())


def new_id() -> str:
    return str(uuid.uuid4())


def connect(path: str) -> sqlite3.Connection:
    """Open a connection in autocommit mode.

    Nothing is grouped into a transaction implicitly: writes that belong
    together must go through ``transaction()`` below.
    """
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    # SQLite leaves foreign keys off unless each connection turns them on.
    conn.execute("PRAGMA foreign_keys = ON")
    # With this on, a REPLACE that removes a row fires that table's DELETE
    # triggers too. The audit log does not depend on it (its own INSERT
    # trigger blocks overwrites on any connection); this is a second layer.
    conn.execute("PRAGMA recursive_triggers = ON")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection):
    """Run a block as one ACID transaction: all of it commits or none does.

    BEGIN IMMEDIATE takes the write lock up front, so two requests changing
    the same rows run one after the other instead of interleaving. Do not
    nest calls.
    """
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def get_db() -> sqlite3.Connection:
    """The current request's connection, opened on first use."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app) -> None:
    app.teardown_appcontext(close_db)


def reset_database(path: str, seed: bool = True) -> dict:
    """Delete the database file, rebuild the schema and (optionally) reseed.

    Returns the seed summary (row counts), or an empty dict without seeding.
    """
    for suffix in ("", "-journal", "-wal", "-shm"):
        try:
            os.remove(path + suffix)
        except FileNotFoundError:
            pass
    Path(path).parent.mkdir(parents=True, exist_ok=True)

    summary: dict = {}
    conn = connect(path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.execute(f"PRAGMA user_version = {int(SCHEMA_VERSION)}")
        if seed:
            from . import seed as seed_module

            summary = seed_module.seed(conn)
    finally:
        conn.close()
    return summary


def ensure_database(path: str) -> bool:
    """Create and seed the database on first run. Returns True if it did.

    An existing file made by an older schema is never altered or deleted
    here: the caller gets a SchemaMismatch telling them how to rebuild it.
    """
    if os.path.exists(path):
        conn = connect(path)
        try:
            found = conn.execute("PRAGMA user_version").fetchone()[0]
        finally:
            conn.close()
        if found != SCHEMA_VERSION:
            raise SchemaMismatch(
                f"The database at {path} was created by a different version of the app "
                f"(schema {found}, this code expects {SCHEMA_VERSION}). "
                "Rebuild it with:  python manage.py reset-db"
            )
        return False
    reset_database(path, seed=True)
    return True
