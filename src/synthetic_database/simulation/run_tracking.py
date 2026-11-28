"""Simulation run tracking operations."""

from datetime import date, datetime

import psycopg

def get_last_completed_date(
    conn: psycopg.Connection,
) -> date | None:
    """Return the latest successfully completed simulation date."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(last_completed_date)
            FROM simulation_runs
            """
        )

        return cursor.fetchone()[0]

def fail_simulation_run(
    conn: psycopg.Connection,
    run_id: int,
) -> None:
    """Mark a simulation run as failed."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT fail_simulation_run(%s)
            """,
            (run_id,),
        )

def get_last_partial_datetime(
    conn: psycopg.Connection,
) -> datetime | None:
    """Return the latest partial simulation checkpoint."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(last_partial_datetime)
            FROM simulation_runs
            """
        )

        return cursor.fetchone()[0]


def update_partial_simulation_checkpoint(
    conn: psycopg.Connection,
    run_id: int,
    completed_datetime: datetime,
) -> None:
    """Record the latest partially simulated datetime."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT update_partial_simulation_checkpoint(
                %s::bigint,
                %s::timestamp
            )
            """,
            (run_id, completed_datetime),
        )

def create_simulation_run(
    conn: psycopg.Connection,
    start_date: date,
    target_end_date: date,
) -> int:
    """Create a simulation run and return its identifier."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT create_simulation_run(%s, %s)
            """,
            (start_date, target_end_date),
        )

        return cursor.fetchone()[0]


def update_simulation_checkpoint(
    conn: psycopg.Connection,
    run_id: int,
    completed_date: date,
) -> None:
    """Record the last successfully simulated date."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT update_simulation_checkpoint(%s, %s)
            """,
            (run_id, completed_date),
        )


def complete_simulation_run(
    conn: psycopg.Connection,
    run_id: int,
) -> None:
    """Mark a simulation run as completed."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT complete_simulation_run(%s)
            """,
            (run_id,),
        )

def fail_abandoned_simulation_runs(
    conn: psycopg.Connection,
) -> int:
    """Mark unfinished simulation runs as failed."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT fail_abandoned_simulation_runs()
            """
        )
        return cursor.fetchone()[0]
