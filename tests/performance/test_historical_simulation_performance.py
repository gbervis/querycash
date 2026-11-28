"""Performance benchmarks for the historical simulation engine."""

from datetime import timedelta
from time import perf_counter

import pytest

from synthetic_database.db import get_connection
from synthetic_database.simulation import runner
from synthetic_database.simulation.run_tracking import (
    create_simulation_run,
)
from synthetic_database.simulation_config import (
    load_simulation_config,
)


BENCHMARK_DAYS = 30
BENCHMARK_SCALE = "small"
BENCHMARK_SEED = 42


@pytest.mark.performance
def test_historical_simulation_30_days() -> None:
    """Benchmark 30 days of historical simulation."""

    config = load_simulation_config()

    start_date = config.start_datetime.date() + timedelta(days=1)
    end_date = start_date + timedelta(days=BENCHMARK_DAYS - 1)

    with get_connection("business_app") as conn:
        run_id = create_simulation_run(
            conn=conn,
            start_date=start_date,
            target_end_date=end_date,
        )
        conn.commit()

        started_at = perf_counter()

        results = runner.simulate_date_range(
            conn=conn,
            start_date=start_date,
            end_date=end_date,
            scale=BENCHMARK_SCALE,
            random_seed=BENCHMARK_SEED,
            run_id=run_id,
            commit_daily=True,
        )

        elapsed_seconds = perf_counter() - started_at

    days_simulated = len(results)

    total_sales = sum(
        result["sales"]
        for result in results
    )
    total_purchase_orders = sum(
        result["purchase_orders"]
        for result in results
    )
    total_goods_receipts = sum(
        result["goods_receipts"]
        for result in results
    )
    total_returns = sum(
        result["returns"]
        for result in results
    )

    days_per_second = days_simulated / elapsed_seconds

    print()
    print("QueryCash Historical Simulation Benchmark")
    print("-----------------------------------------")
    print(f"Period: {days_simulated} days")
    print(f"Scale: {BENCHMARK_SCALE}")
    print(f"Seed: {BENCHMARK_SEED}")
    print(f"Elapsed: {elapsed_seconds:.2f} s")
    print(f"Throughput: {days_per_second:.2f} days/s")
    print(f"Sales: {total_sales:,}")
    print(f"Purchase orders: {total_purchase_orders:,}")
    print(f"Goods receipts: {total_goods_receipts:,}")
    print(f"Returns: {total_returns:,}")

    assert days_simulated == BENCHMARK_DAYS
