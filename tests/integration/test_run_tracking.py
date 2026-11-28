"""Integration tests for simulation run tracking."""

from datetime import date, datetime

import psycopg
import pytest

from synthetic_database.simulation.run_tracking import (
    create_simulation_run,
    get_last_partial_datetime,
    update_partial_simulation_checkpoint,
)


def test_partial_checkpoint_starts_as_null(
    db_connection: psycopg.Connection,
):
    """A newly created simulation run should have no partial checkpoint."""

    run_id = create_simulation_run(
        conn=db_connection,
        start_date=date(2021, 3, 1),
        target_end_date=date(2021, 3, 10),
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT last_partial_datetime
            FROM simulation_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )
        last_partial_datetime = cursor.fetchone()[0]

    assert last_partial_datetime is None


def test_update_partial_simulation_checkpoint(
    db_connection: psycopg.Connection,
):
    """A partial checkpoint should be persisted for the simulation run."""

    run_id = create_simulation_run(
        conn=db_connection,
        start_date=date(2021, 3, 1),
        target_end_date=date(2021, 3, 10),
    )

    checkpoint = datetime(2021, 3, 5, 14, 30, 45)

    update_partial_simulation_checkpoint(
        conn=db_connection,
        run_id=run_id,
        completed_datetime=checkpoint,
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT last_partial_datetime
            FROM simulation_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )
        stored_checkpoint = cursor.fetchone()[0]

    assert stored_checkpoint == checkpoint


def test_get_last_partial_datetime(
    db_connection: psycopg.Connection,
):
    """The latest partial checkpoint should be returned."""

    first_run_id = create_simulation_run(
        conn=db_connection,
        start_date=date(2021, 4, 1),
        target_end_date=date(2021, 4, 10),
    )

    second_run_id = create_simulation_run(
        conn=db_connection,
        start_date=date(2021, 4, 1),
        target_end_date=date(2021, 4, 10),
    )

    first_checkpoint = datetime(2021, 4, 4, 12, 0)
    second_checkpoint = datetime(2021, 4, 6, 18, 30)

    update_partial_simulation_checkpoint(
        conn=db_connection,
        run_id=first_run_id,
        completed_datetime=first_checkpoint,
    )

    update_partial_simulation_checkpoint(
        conn=db_connection,
        run_id=second_run_id,
        completed_datetime=second_checkpoint,
    )

    assert get_last_partial_datetime(db_connection) == second_checkpoint


def test_partial_checkpoint_rejects_unknown_run(
    db_connection: psycopg.Connection,
):
    """Updating a nonexistent simulation run should fail."""

    with pytest.raises(psycopg.Error):
        update_partial_simulation_checkpoint(
            conn=db_connection,
            run_id=9_999_999_999,
            completed_datetime=datetime(2021, 3, 5, 12, 0),
        )

    db_connection.rollback()


def test_partial_checkpoint_must_be_within_run_range(
    db_connection: psycopg.Connection,
):
    """A partial checkpoint outside the run range should be rejected."""

    run_id = create_simulation_run(
        conn=db_connection,
        start_date=date(2021, 5, 1),
        target_end_date=date(2021, 5, 10),
    )

    with pytest.raises(psycopg.errors.CheckViolation):
        update_partial_simulation_checkpoint(
            conn=db_connection,
            run_id=run_id,
            completed_datetime=datetime(2021, 5, 11, 12, 0),
        )

    db_connection.rollback()
