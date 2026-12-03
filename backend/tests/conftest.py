"""Test setup: a real PostgreSQL database (TEST_DATABASE_URL), migrated from scratch once
per session; every test runs inside a transaction that is rolled back afterwards."""

from pathlib import Path

import pytest
from flask_migrate import upgrade
from sqlalchemy import text

from app import create_app
from app.extensions import db, limiter

MIGRATIONS = str(Path(__file__).resolve().parents[1] / "migrations")


@pytest.fixture(scope="session")
def app():
    app = create_app("testing")
    with app.app_context():
        with db.engine.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
        upgrade(directory=MIGRATIONS)
        db.engine.dispose()
    return app


@pytest.fixture(autouse=True)
def _rollback(app):
    """Point the app's engine at one connection with an open transaction.

    Services still call commit(); with join_transaction_mode="create_savepoint" those
    commits only release savepoints, and the outer transaction is rolled back here.
    """
    with app.app_context():
        engines = db.engines
        engine = engines[None]
        connection = engine.connect()
        transaction = connection.begin()
        engines[None] = connection
        db.session.remove()
        db.session.configure(join_transaction_mode="create_savepoint")
        limiter.reset()
        try:
            yield
        finally:
            db.session.remove()
            engines[None] = engine
            transaction.rollback()
            connection.close()


@pytest.fixture
def client(app):
    return app.test_client()
