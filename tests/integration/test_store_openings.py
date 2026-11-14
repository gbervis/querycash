from datetime import date, datetime
import random

import pytest
import psycopg

from synthetic_database.simulation.stores import simulate_store_openings

def test_create_store(db_connection):
    opening_datetime = datetime(2021, 1, 25, 0, 0)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT create_store(
                %s::varchar,
                %s::varchar,
                %s::varchar,
                %s::varchar,
                %s::varchar,
                %s::date,
                %s::timestamp
            )
            """,
            (
                "QueryCash Dallas Downtown",
                "1900 Main Street",
                "Dallas",
                "75201",
                "Medium Supermarket",
                date(2021, 1, 25),
                opening_datetime,
            ),
        )

        store_id = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                store_name,
                city,
                store_format,
                opening_date,
                is_active,
                created_at
            FROM stores
            WHERE store_id = %s
            """,
            (store_id,),
        )

        store = cur.fetchone()

    assert store == (
        "QueryCash Dallas Downtown",
        "Dallas",
        "Medium Supermarket",
        date(2021, 1, 25),
        True,
        opening_datetime,
    )

def test_create_store_rejects_wrong_opening_date(db_connection):
    with pytest.raises(
        psycopg.errors.RaiseException,
        match="Store must be created on its opening date",
    ):
        with db_connection.cursor() as cur:
            cur.execute(
                """
                SELECT create_store(
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::date,
                    %s::timestamp
                )
                """,
                (
                    "QueryCash Test Store",
                    "100 Test Street",
                    "Test City",
                    "00000",
                    "Convenience",
                    date(2024, 6, 10),
                    datetime(2024, 6, 9, 0, 0),
                ),
            )

def test_create_store_rejects_duplicate_store_name(db_connection):
    params = (
        "QueryCash Test Store",
        "100 Test Street",
        "Test City",
        "00000",
        "Convenience",
        date(2024, 6, 10),
        datetime(2024, 6, 10, 0, 0),
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT create_store(
                %s::varchar,
                %s::varchar,
                %s::varchar,
                %s::varchar,
                %s::varchar,
                %s::date,
                %s::timestamp
            )
            """,
            params,
        )

    with pytest.raises(psycopg.errors.UniqueViolation):
        with db_connection.cursor() as cur:
            cur.execute(
                """
                SELECT create_store(
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::date,
                    %s::timestamp
                )
                """,
                params,
            )

def test_simulate_store_openings_does_nothing_without_scheduled_opening(
    db_connection,
):
    rng = random.Random(42)

    opened = simulate_store_openings(
        conn=db_connection,
        rng=rng,
        simulation_date=date(2021, 1, 24),
    )

    assert opened == 0


def test_simulate_store_openings_creates_scheduled_store(
    db_connection,
):
    rng = random.Random(42)

    opened = simulate_store_openings(
        conn=db_connection,
        rng=rng,
        simulation_date=date(2021, 1, 25),
    )

    assert opened == 1

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                store_name,
                city,
                store_format,
                opening_date,
                is_active,
                created_by
            FROM stores
            WHERE store_name = %s
            """,
            ("QueryCash Dallas Downtown",),
        )

        store = cur.fetchone()

    assert store == (
        "QueryCash Dallas Downtown",
        "Dallas",
        "Medium Supermarket",
        date(2021, 1, 25),
        True,
        "test_runner",
    )

def test_store_opening_creates_initial_workforce(
    db_connection,
):
    rng = random.Random(42)

    opened = simulate_store_openings(
        conn=db_connection,
        rng=rng,
        simulation_date=date(2021, 1, 25),
    )

    assert opened == 1

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) AS total_employees,
                COUNT(*) FILTER (
                    WHERE e.is_active = true
                ) AS active_employees
            FROM employees e
            JOIN stores s
                ON s.store_id = e.store_id
            WHERE s.store_name = %s
            """,
            ("QueryCash Dallas Downtown",),
        )

        total_employees, active_employees = cur.fetchone()

        cur.execute(
            """
            SELECT COUNT(*)
            FROM employment_contracts ec
            JOIN employees e
                ON e.employee_id = ec.employee_id
            JOIN stores s
                ON s.store_id = e.store_id
            WHERE s.store_name = %s
              AND ec.end_date IS NULL
            """,
            ("QueryCash Dallas Downtown",),
        )

        active_contracts = cur.fetchone()[0]

    assert total_employees == 35
    assert active_employees == 35
    assert active_contracts == 35

def test_store_opening_creates_expected_staffing(
    db_connection,
):
    rng = random.Random(42)

    simulate_store_openings(
        conn=db_connection,
        rng=rng,
        simulation_date=date(2021, 1, 25),
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                er.role_name,
                COUNT(*) AS employee_count
            FROM employees e
            JOIN employee_roles er
                ON er.role_id = e.role_id
            JOIN stores s
                ON s.store_id = e.store_id
            WHERE s.store_name = %s
              AND e.is_active = true
            GROUP BY er.role_name
            """,
            ("QueryCash Dallas Downtown",),
        )

        actual_staffing = dict(cur.fetchall())

    assert actual_staffing == {
        "Store Manager": 1,
        "Assistant Manager": 2,
        "Supervisor": 3,
        "Cashier": 12,
        "Stock Assistant": 8,
        "Customer Service": 3,
        "Online Picker": 6,
    }

def test_store_opening_creates_initial_inventory(
    db_connection,
):
    rng = random.Random(42)

    simulate_store_openings(
        conn=db_connection,
        rng=rng,
        simulation_date=date(2021, 1, 25),
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM products
            WHERE is_active = true
            """
        )

        active_products = cur.fetchone()[0]

        expected_inventory = round(
            active_products * 0.60
        )

        cur.execute(
            """
            SELECT
                COUNT(*),
                MIN(i.stock_on_hand),
                MAX(i.stock_on_hand),
                MIN(i.reorder_level),
                MAX(i.reorder_level)
            FROM inventory i
            JOIN stores s
                ON s.store_id = i.store_id
            WHERE s.store_name = %s
            """,
            ("QueryCash Dallas Downtown",),
        )

        (
            inventory_count,
            minimum_stock,
            maximum_stock,
            minimum_reorder,
            maximum_reorder,
        ) = cur.fetchone()

    assert inventory_count == expected_inventory

    assert 10 <= minimum_stock <= 60
    assert 10 <= maximum_stock <= 60

    assert 10 <= minimum_reorder <= 20
    assert 10 <= maximum_reorder <= 20
