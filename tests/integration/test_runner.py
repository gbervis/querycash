"""Integration tests for synthetic business simulation orchestration."""

from datetime import date, datetime, time, timedelta
import random

import pytest
from unittest.mock import patch

from synthetic_database.simulation.runner import (
    get_daily_seed,
    get_yearly_seed,
    is_event_within_window,
    is_first_business_day_of_month,
    simulate_day,
    simulate_date_range,
)

from synthetic_database.simulation.run_tracking import (
    create_simulation_run,
)

from synthetic_database.simulation.supplier_costs import (
    get_annual_inflation,
)

TEST_DATE = date(2021, 1, 4)


def test_simulate_day_runs_business_activity(
    db_connection,
):
    result = simulate_day(
        db_connection,
        TEST_DATE,
        scale="small",
        rng=random.Random(42),
        annual_inflation=0.03,
    )

    assert result["date"] == TEST_DATE
    assert result["sales"] > 0
    assert result["returns"] >= 0
    assert result["purchase_orders"] >= 0
    assert result["goods_receipts"] >= 0
    assert result["supplier_cost_changes"] >= 0
    assert result["product_price_changes"] >= 0


def test_simulate_day_skips_sunday(
    db_connection,
):
    sunday = date(2021, 1, 10)

    result = simulate_day(
        db_connection,
        sunday,
        scale="small",
        rng=random.Random(42),
        annual_inflation=0.03,
    )

    assert result == {
        "date": sunday,
        "supplier_cost_changes": 0,
        "product_price_changes": 0,
        "goods_receipts": 0,
        "sales": 0,
        "returns": 0,
        "purchase_orders": 0,
        "new_customers": 0,
        "inactive_customers": 0,
        "silver_upgrades": 0,
        "gold_upgrades": 0,
        "employee_departures": 0,
        "employee_replacement_hires": 0,
        "employee_promotions": 0,
        "employee_growth_hires": 0,
        "stores_opened": 0,
    }


def test_simulate_date_range_includes_all_dates(
    db_connection,
):
    start_date = date(2021, 1, 4)
    end_date = date(2021, 1, 10)

    run_id = create_simulation_run(
        conn=db_connection,
        start_date=start_date,
        target_end_date=end_date,
    )
    
    results = simulate_date_range(
        db_connection,
        start_date,
        end_date,
        scale="small",
        random_seed=42,
        run_id=run_id,
        commit_daily=False,
    )

    assert len(results) == 7
    assert results[0]["date"] == start_date
    assert results[-1]["date"] == end_date

    sunday_result = results[-1]

    assert sunday_result["supplier_cost_changes"] == 0
    assert sunday_result["product_price_changes"] == 0
    assert sunday_result["sales"] == 0
    assert sunday_result["returns"] == 0
    assert sunday_result["goods_receipts"] == 0
    assert sunday_result["purchase_orders"] == 0


def test_simulate_date_range_rejects_invalid_range(
    db_connection,
):
    start_date = date(2021, 1, 10)
    end_date = date(2021, 1, 4)

    try:
        simulate_date_range(
            db_connection,
            start_date,
            end_date,
            scale="small",
            random_seed=42,
            run_id=0,
            commit_daily=False,
        )
    except ValueError as exc:
        assert str(exc) == (
            "end_date must be greater than or equal to start_date"
        )
    else:
        raise AssertionError(
            "Expected ValueError was not raised"
        )


def test_supplier_costs_are_not_reviewed_on_regular_day(
    db_connection,
):
    result = simulate_day(
        conn=db_connection,
        simulation_date=date(2021, 1, 12),
        scale="small",
        rng=random.Random(42),
        annual_inflation=0.03,
    )

    assert result["supplier_cost_changes"] == 0


def test_supplier_costs_are_reviewed_on_first_business_day(
    db_connection,
    next_simulation_month,
):
    result = simulate_day(
        conn=db_connection,
        simulation_date=next_simulation_month.date(),
        scale="small",
        rng=random.Random(42),
        annual_inflation=0.03,
    )

    assert result["supplier_cost_changes"] > 0


def test_product_prices_are_not_reviewed_on_regular_day(
    db_connection,
):
    result = simulate_day(
        conn=db_connection,
        simulation_date=date(2021, 1, 12),
        scale="small",
        rng=random.Random(42),
        annual_inflation=0.03,
    )

    assert result["product_price_changes"] == 0


def test_product_prices_are_reviewed_on_first_business_day(
    db_connection,
    next_simulation_month,
):
    result = simulate_day(
        conn=db_connection,
        simulation_date=next_simulation_month.date(),
        scale="small",
        rng=random.Random(42),
        annual_inflation=0.03,
    )

    assert result["product_price_changes"] > 0

def test_loyalty_review_does_not_run_every_month(
    db_connection,
):
    result = simulate_day(
        db_connection,
        date(2021, 5, 3),
        scale="small",
        rng=random.Random(42),
        annual_inflation=0.03,
    )

    assert result["gold_upgrades"] == 0
    assert result["silver_upgrades"] == 0

def test_daily_seed_is_deterministic():
    simulation_date = date(2021, 3, 5)

    first_seed = get_daily_seed(
        random_seed=42,
        simulation_date=simulation_date,
    )

    second_seed = get_daily_seed(
        random_seed=42,
        simulation_date=simulation_date,
    )

    assert first_seed == second_seed


def test_daily_seed_changes_by_date():
    first_seed = get_daily_seed(
        random_seed=42,
        simulation_date=date(2021, 3, 5),
    )

    second_seed = get_daily_seed(
        random_seed=42,
        simulation_date=date(2021, 3, 6),
    )

    assert first_seed != second_seed


def test_yearly_seed_is_deterministic():
    first_seed = get_yearly_seed(
        random_seed=42,
        year=2021,
    )

    second_seed = get_yearly_seed(
        random_seed=42,
        year=2021,
    )

    assert first_seed == second_seed

def test_simulation_preserves_last_checkpoint_after_failure(
    db_connection,
):
    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(last_completed_date)
            FROM simulation_runs
            """
        )
        last_completed_date = cursor.fetchone()[0]
    
    start_date = last_completed_date + timedelta(days=1)
    end_date = start_date + timedelta(days=2)
    failure_date = end_date

    run_id = create_simulation_run(
        conn=db_connection,
        start_date=start_date,
        target_end_date=end_date,
    )

    db_connection.commit()

    original_simulate_day = simulate_day

    def failing_simulate_day(*args, **kwargs):
        simulation_date = kwargs["simulation_date"]

        if simulation_date == failure_date:
            raise RuntimeError("Simulated failure")

        return original_simulate_day(*args, **kwargs)

    with patch(
        "synthetic_database.simulation.runner.simulate_day",
        side_effect=failing_simulate_day,
    ):
        with pytest.raises(
            RuntimeError,
            match="Simulated failure",
        ):
            simulate_date_range(
                conn=db_connection,
                start_date=start_date,
                end_date=end_date,
                scale="small",
                random_seed=42,
                run_id=run_id,
            )

    db_connection.rollback()

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT last_completed_date
            FROM simulation_runs
            WHERE run_id = %s
            """,
            (run_id,),
        )

        last_completed_date = cursor.fetchone()[0]

    assert last_completed_date == failure_date - timedelta(days=1)

def test_is_event_within_partial_day_window():
    simulation_date = date(2021, 2, 1)
    from_datetime = datetime(2021, 2, 1, 7, 30)
    until_datetime = datetime(2021, 2, 1, 8, 30)

    assert is_event_within_window(
        simulation_date,
        time(hour=8),
        from_datetime,
        until_datetime,
    )

    assert not is_event_within_window(
        simulation_date,
        time(hour=7),
        from_datetime,
        until_datetime,
    )

    assert not is_event_within_window(
        simulation_date,
        time(hour=9),
        from_datetime,
        until_datetime,
    )


def test_is_event_within_window_for_full_day():
    assert is_event_within_window(
        date(2021, 2, 1),
        time(hour=23),
        None,
        None,
    )

def test_simulate_day_respects_partial_day_cutoff(
    db_connection,
):
    simulation_date = date(2021, 2, 1)
    until_datetime = datetime(
        2021,
        2,
        1,
        6,
        59,
        59,
    )

    daily_rng = random.Random(
        get_daily_seed(
            42,
            simulation_date,
        )
    )

    yearly_rng = random.Random(
        get_yearly_seed(
            42,
            simulation_date.year,
        )
    )

    annual_inflation = get_annual_inflation(
        yearly_rng
    )

    result = simulate_day(
        conn=db_connection,
        simulation_date=simulation_date,
        scale="small",
        rng=daily_rng,
        annual_inflation=annual_inflation,
        until_datetime=until_datetime,
    )

    assert result["product_price_changes"] == 0
    assert result["new_customers"] == 0
    assert result["inactive_customers"] == 0
    assert result["goods_receipts"] == 0
    assert result["sales"] == 0
    assert result["returns"] == 0
    assert result["purchase_orders"] == 0
    assert result["silver_upgrades"] == 0
    assert result["gold_upgrades"] == 0
    assert result["employee_departures"] == 0
    assert result["employee_replacement_hires"] == 0
    assert result["employee_promotions"] == 0
    assert result["employee_growth_hires"] == 0

def test_is_event_within_window_excludes_from_datetime():
    simulation_date = date(2021, 2, 1)
    checkpoint = datetime(2021, 2, 1, 8, 0)

    assert not is_event_within_window(
        simulation_date,
        time(hour=8),
        checkpoint,
        None,
    )
