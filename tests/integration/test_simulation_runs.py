"""Integration tests for simulation run tracking."""

from datetime import date

import pytest

from synthetic_database.db import get_connection

from synthetic_database.simulation.run_tracking import (
    complete_simulation_run,
    create_simulation_run,
    fail_abandoned_simulation_runs,
    fail_simulation_run,
    get_last_completed_date,
    update_simulation_checkpoint,
)

@pytest.fixture
def business_connection():
    """Provide a business connection and roll back changes after each test."""
    conn = get_connection("business_app")

    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


def test_business_app_can_create_simulation_run(
    business_connection,
):
    with business_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT create_simulation_run(%s, %s)
            """,
            (
                date(2021, 1, 4),
                date(2021, 3, 1),
            ),
        )

        run_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT
                start_date,
                target_end_date,
                last_completed_date,
                status,
                finished_at
            FROM simulation_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        row = cursor.fetchone()

    assert row == (
        date(2021, 1, 4),
        date(2021, 3, 1),
        None,
        "running",
        None,
    )


def test_business_app_can_update_simulation_checkpoint(
    business_connection,
):
    with business_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT create_simulation_run(%s, %s)
            """,
            (
                date(2021, 1, 4),
                date(2021, 3, 1),
            ),
        )

        run_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT update_simulation_checkpoint(%s, %s)
            """,
            (
                run_id,
                date(2021, 1, 10),
            ),
        )

        cursor.execute(
            """
            SELECT last_completed_date
            FROM simulation_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        last_completed_date = cursor.fetchone()[0]

    assert last_completed_date == date(2021, 1, 10)


def test_business_app_can_complete_simulation_run(
    business_connection,
):
    with business_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT create_simulation_run(%s, %s)
            """,
            (
                date(2021, 1, 4),
                date(2021, 3, 1),
            ),
        )

        run_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT update_simulation_checkpoint(%s, %s)
            """,
            (
                run_id,
                date(2021, 3, 1),
            ),
        )

        cursor.execute(
            """
            SELECT complete_simulation_run(%s)
            """,
            (run_id,),
        )

        cursor.execute(
            """
            SELECT
                last_completed_date,
                status,
                finished_at
            FROM simulation_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        row = cursor.fetchone()

    assert row[0] == date(2021, 3, 1)
    assert row[1] == "completed"
    assert row[2] is not None

def test_get_last_completed_date_returns_latest_checkpoint(
    business_connection,
):
    with business_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT create_simulation_run(%s, %s)
            """,
            (
                date(2021, 4, 1),
                date(2021, 4, 10),
            ),
        )

        run_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT update_simulation_checkpoint(%s, %s)
            """,
            (
                run_id,
                date(2021, 4, 5),
            ),
        )

    last_completed_date = get_last_completed_date(
        business_connection
    )

    assert last_completed_date == date(2021, 4, 5)

def test_fail_simulation_run_preserves_checkpoint(
    business_connection,
):
    start_date = date(2021, 5, 1)
    target_end_date = date(2021, 5, 10)
    completed_date = date(2021, 5, 4)

    run_id = create_simulation_run(
        conn=business_connection,
        start_date=start_date,
        target_end_date=target_end_date,
    )

    update_simulation_checkpoint(
        conn=business_connection,
        run_id=run_id,
        completed_date=completed_date,
    )

    fail_simulation_run(
        conn=business_connection,
        run_id=run_id,
    )

    with business_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                status,
                finished_at,
                last_completed_date
            FROM simulation_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        status, finished_at, last_completed_date = (
            cursor.fetchone()
        )

    assert status == "failed"
    assert finished_at is not None
    assert last_completed_date == completed_date

def test_fail_abandoned_simulation_runs(
    business_connection,
):
    first_run_id = create_simulation_run(
        conn=business_connection,
        start_date=date(2021, 6, 1),
        target_end_date=date(2021, 6, 5),
    )

    second_run_id = create_simulation_run(
        conn=business_connection,
        start_date=date(2021, 6, 6),
        target_end_date=date(2021, 6, 10),
    )

    failed_count = fail_abandoned_simulation_runs(
        business_connection
    )

    assert failed_count >= 2

    with business_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                status,
                finished_at
            FROM simulation_runs
            WHERE run_id IN (%s, %s)
            ORDER BY run_id
            """,
            (first_run_id, second_run_id),
        )

        runs = cursor.fetchall()

    assert len(runs) == 2

    for status, finished_at in runs:
        assert status == "failed"
        assert finished_at is not None
