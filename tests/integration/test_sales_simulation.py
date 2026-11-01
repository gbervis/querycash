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
