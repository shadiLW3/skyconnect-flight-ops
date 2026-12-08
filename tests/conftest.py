"""Shared fixtures. Every test gets its own copy of a freshly seeded database."""
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app, db  # noqa: E402


@pytest.fixture(scope="session")
def seeded_template(tmp_path_factory):
    """Seed once per test run (password hashing is deliberately slow)."""
    path = tmp_path_factory.mktemp("template") / "template.sqlite3"
    db.reset_database(str(path))
    return path


@pytest.fixture()
def app(tmp_path, seeded_template):
    path = tmp_path / "test.sqlite3"
    shutil.copy(seeded_template, path)
    return create_app({"TESTING": True, "DATABASE": str(path), "SECRET_KEY": "test-only-key"})


@pytest.fixture()
def conn(app):
    connection = db.connect(app.config["DATABASE"])
    yield connection
    connection.close()


@pytest.fixture()
def client(app):
    return app.test_client()
