"""Shared fixtures for PostgreSQL integration tests."""

import pytest

from synthetic_database.db import get_connection


@pytest.fixture
def db_connection():
    """Provide a database connection and roll back changes after each test."""
    conn = get_connection("test_runner")

    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()