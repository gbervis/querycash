"""Shared fixtures for PostgreSQL integration tests."""

from datetime import datetime, timedelta

import pytest

from synthetic_database.db import get_connection
from synthetic_database.simulation_config import (
    load_simulation_config,
)


@pytest.fixture
def db_connection():
    """Provide a database connection and roll back changes after each test."""
    conn = get_connection("test_runner")

    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()

@pytest.fixture
def next_simulation_month() -> datetime:
    config = load_simulation_config()

    if config.end_datetime is None:
        raise ValueError(
            "end_datetime must be configured for integration tests"
        )

    end_datetime = config.end_datetime

    if end_datetime.month == 12:
        result = datetime(
            end_datetime.year + 1,
            1,
            1,
        )
    else:
        result = datetime(
            end_datetime.year,
            end_datetime.month + 1,
            1,
        )

    while result.weekday() == 6:
        result += timedelta(days=1)

    return result

@pytest.fixture
def simulation_end_datetime() -> datetime:
    """Return the configured simulation end date at noon."""
    config = load_simulation_config()

    if config.end_datetime is None:
        raise ValueError(
            "end_datetime must be configured for integration tests"
        )

    return config.end_datetime.replace(
        hour=12,
        minute=0,
        second=0,
        microsecond=0,
    )

@pytest.fixture
def simulation_start_datetime() -> datetime:
    """Return the configured simulation start datetime."""
    config = load_simulation_config()

    return config.start_datetime
