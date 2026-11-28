"""Integration tests for synthetic sales simulation."""

import random
from datetime import datetime

from synthetic_database.simulation.sales import (
    generate_sale_time,
    simulate_sales,
    simulate_sales_day,
)

import pytest
from synthetic_database.db import get_connection

def test_generate_sale_time_is_within_business_hours():
    rng = random.Random(42)

    for _ in range(100):
        sale_time = generate_sale_time(
            datetime(2021, 1, 4),
            rng,
        )

        assert 8 <= sale_time.hour < 22


def test_simulate_sales_day_creates_no_sales_on_sunday(
    db_connection,
):
    rng = random.Random(42)

    total_sales = simulate_sales_day(
        conn=db_connection,
        simulation_date=datetime(2021, 1, 3),  # Sunday
        rng=rng,
        scale="small",
    )

    assert total_sales == 0


def test_simulate_sales_day_creates_sales_on_weekday(
    db_connection,
):
    rng = random.Random(42)

    total_sales = simulate_sales_day(
        conn=db_connection,
        simulation_date=datetime(2021, 1, 4),  # Monday
        rng=rng,
        scale="small",
    )

    assert total_sales > 0

def test_simulate_sales_day_respects_until_datetime(
    db_connection,
):
    simulation_date = datetime(2021, 1, 4)
    until_datetime = datetime(2021, 1, 4, 12, 0)

    rng = random.Random(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            "SELECT COALESCE(MAX(sale_id), 0) FROM sales;"
        )
        previous_max_sale_id = cursor.fetchone()[0]

    total_sales = simulate_sales_day(
        conn=db_connection,
        simulation_date=simulation_date,
        rng=rng,
        scale="small",
        until_datetime=until_datetime,
    )

    assert total_sales > 0

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(sale_datetime)
            FROM sales
            WHERE sale_id > %s;
            """,
            (previous_max_sale_id,),
        )

        latest_sale = cursor.fetchone()[0]

    assert latest_sale is not None
    assert latest_sale <= until_datetime

def test_simulate_sales_day_before_opening_creates_no_sales(
    db_connection,
):
    simulation_date = datetime(2021, 1, 4)
    until_datetime = datetime(2021, 1, 4, 7, 0)

    rng = random.Random(42)

    sales_count = simulate_sales_day(
        conn=db_connection,
        simulation_date=simulation_date,
        rng=rng,
        scale="small",
        until_datetime=until_datetime,
    )

    assert sales_count == 0

def test_simulate_sales_creates_sales_across_date_range(
    db_connection,
):
    rng = random.Random(42)

    total_sales = simulate_sales(
        conn=db_connection,
        start_datetime=datetime(2021, 1, 4),
        end_datetime=datetime(2021, 1, 6),
        rng=rng,
        scale="small",
    )

    assert total_sales > 0

def test_simulate_sales_rejects_invalid_date_range(
    db_connection,
):
    rng = random.Random(42)

    with pytest.raises(ValueError):
        simulate_sales(
            conn=db_connection,
            start_datetime=datetime(2021, 1, 6),
            end_datetime=datetime(2021, 1, 4),
            rng=rng,
            scale="small",
        )

def test_simulate_sales_day_respects_datetime_window(
    db_connection,
):
    """Sales should only be created inside the requested time window."""

    simulation_date = datetime(2021, 1, 4)
    from_datetime = datetime(2021, 1, 4, 12, 0)
    until_datetime = datetime(2021, 1, 4, 18, 0)

    rng = random.Random(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            "SELECT COALESCE(MAX(sale_id), 0) FROM sales;"
        )
        previous_max_sale_id = cursor.fetchone()[0]

    total_sales = simulate_sales_day(
        conn=db_connection,
        simulation_date=simulation_date,
        rng=rng,
        scale="small",
        from_datetime=from_datetime,
        until_datetime=until_datetime,
    )

    assert total_sales > 0

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                MIN(sale_datetime),
                MAX(sale_datetime)
            FROM sales
            WHERE sale_id > %s;
            """,
            (previous_max_sale_id,),
        )

        earliest_sale, latest_sale = cursor.fetchone()

    assert earliest_sale is not None
    assert latest_sale is not None

    assert earliest_sale > from_datetime
    assert latest_sale <= until_datetime

def test_simulate_sales_day_window_before_opening_creates_no_sales(
    db_connection,
):
    """A time window before store opening should create no sales."""

    sales_count = simulate_sales_day(
        conn=db_connection,
        simulation_date=datetime(2021, 1, 4),
        rng=random.Random(42),
        scale="small",
        from_datetime=datetime(2021, 1, 4, 6, 0),
        until_datetime=datetime(2021, 1, 4, 7, 0),
    )

    assert sales_count == 0
