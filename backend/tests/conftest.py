"""Pytest fixtures for FORENSIQx backend tests."""

from __future__ import annotations

import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def app(tmp_path):
    """Create a fresh application instance configured for testing."""
    application = create_app(
        "testing",
        overrides={
            "EVIDENCE_STORAGE_ROOT": tmp_path / "storage",
            "EVIDENCE_ORIGINALS_DIR": tmp_path / "storage" / "originals",
            "EVIDENCE_WORKING_DIR": tmp_path / "storage" / "working",
            "EVIDENCE_REDACTED_DIR": tmp_path / "storage" / "redacted",
        },
    )
    # Recreate storage directories inside isolated tmp_path.
    for key in (
        "EVIDENCE_STORAGE_ROOT",
        "EVIDENCE_ORIGINALS_DIR",
        "EVIDENCE_WORKING_DIR",
        "EVIDENCE_REDACTED_DIR",
    ):
        application.config[key].mkdir(parents=True, exist_ok=True)

    with application.app_context():
        yield application
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    """Return a Flask test client bound to the testing app."""
    return app.test_client()


@pytest.fixture()
def db_session(app):
    """Create all tables in isolated in-memory SQLite for a single test."""
    assert app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///:memory:") or (
        "test" in app.config["SQLALCHEMY_DATABASE_URI"].lower()
    ), "Refusing to run model tests against a non-test database."

    db.create_all()
    try:
        yield db.session
    finally:
        db.session.rollback()
        db.session.remove()
        db.drop_all()
