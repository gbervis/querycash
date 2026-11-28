"""Run the synthetic business simulation."""

from datetime import datetime, timedelta
import random

from synthetic_database.db import get_connection
from synthetic_database.simulation.live_runner import (
    run_live_sales,
)
from synthetic_database.simulation.runner import (
    get_daily_seed,
    get_yearly_seed,
    simulate_date_range,
    simulate_day,
)
from synthetic_database.simulation.run_tracking import (
    complete_simulation_run,
    create_simulation_run,
    fail_abandoned_simulation_runs,
    fail_simulation_run,
    get_last_completed_date,
)
from synthetic_database.simulation.supplier_costs import (
    get_annual_inflation,
)
from synthetic_database.simulation_config import (
    load_simulation_config,
)


DATABASE_USER = "business_app"


def run_simulation() -> None:
    """Run the configured synthetic business simulation."""

    config = load_simulation_config()

    conn = get_connection(DATABASE_USER)

    try:
        # Pure live mode starts immediately from wall-clock time.
        if config.mode == "live":
            run_live_sales(
                conn=conn,
                scale=config.scale,
                random_seed=config.random_seed,
                live_profile=config.live_profile,
            )
            return

        if config.start_datetime is None:
            raise ValueError(
                "start_datetime must be configured "
                "for historical simulation"
            )

        configured_start_date = config.start_datetime.date()

        partial_end_datetime = None

        # Historical mode requires an explicit end date.
        if config.mode == "historical":
            if config.end_datetime is None:
                raise ValueError(
                    "end_datetime must be configured "
                    "for historical simulation"
                )

            historical_end_date = config.end_datetime.date()

        # Historical-live simulates only complete historical days
        # through the daily checkpoint mechanism. If the configured
        # range reaches today, today's activity is simulated only
        # through the current wall-clock time before switching to live.
        elif config.mode == "historical_live":
            now = datetime.now()
            today = now.date()

            if config.end_datetime is None:
                historical_end_date = today - timedelta(days=1)
                partial_end_datetime = now

            elif config.end_datetime.date() < today:
                historical_end_date = config.end_datetime.date()

            else:
                historical_end_date = today - timedelta(days=1)
                partial_end_datetime = min(
                    config.end_datetime,
                    now,
                )

        else:
            raise ValueError(
                f"Unsupported simulation mode: {config.mode}"
            )

        abandoned_runs = fail_abandoned_simulation_runs(conn)
        conn.commit()

        if abandoned_runs:
            print(
                f"Marked {abandoned_runs} abandoned "
                f"simulation run(s) as failed."
            )

        last_completed_date = get_last_completed_date(conn)

        if last_completed_date is None:
            start_date = (
                configured_start_date
                + timedelta(days=1)
            )
        else:
            start_date = max(
                configured_start_date,
                last_completed_date + timedelta(days=1),
            )

        results: list[dict] = []

        if start_date <= historical_end_date:
            print(
                f"Running simulation from {start_date} "
                f"to {historical_end_date} "
                f"(scale={config.scale}, "
                f"seed={config.random_seed})"
            )

            run_id = None

            try:
                run_id = create_simulation_run(
                    conn=conn,
                    start_date=start_date,
                    target_end_date=historical_end_date,
                )

                conn.commit()

                results = simulate_date_range(
                    conn=conn,
                    start_date=start_date,
                    end_date=historical_end_date,
                    scale=config.scale,
                    random_seed=config.random_seed,
                    run_id=run_id,
                )

                complete_simulation_run(
                    conn=conn,
                    run_id=run_id,
                )

                conn.commit()

            except Exception:
                conn.rollback()

                if run_id is not None:
                    fail_simulation_run(
                        conn=conn,
                        run_id=run_id,
                    )
                    conn.commit()

                raise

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

            print()
            print("Historical simulation completed successfully.")
            print(f"Days simulated: {len(results)}")
            print(f"Sales: {total_sales}")
            print(
                f"Purchase orders: {total_purchase_orders}"
            )
            print(
                f"Goods receipts: {total_goods_receipts}"
            )
            print(f"Returns: {total_returns}")

        else:
            print(
                "Nothing to simulate as complete historical days. "
                f"Business activity is already simulated "
                f"through {last_completed_date}."
            )

        # Historical-live may need to populate today's activity
        # through the current wall-clock time before entering live mode.
        #
        # This partial day deliberately does not update
        # last_completed_date because that checkpoint represents
        # fully completed simulation days only.
        if (
            config.mode == "historical_live"
            and partial_end_datetime is not None
            and configured_start_date <= partial_end_datetime.date()
        ):
            partial_date = partial_end_datetime.date()

            daily_rng = random.Random(
                get_daily_seed(
                    config.random_seed,
                    partial_date,
                )
            )

            yearly_rng = random.Random(
                get_yearly_seed(
                    config.random_seed,
                    partial_date.year,
                )
            )

            annual_inflation = get_annual_inflation(
                yearly_rng
            )

            print()
            print(
                "Simulating partial business day through "
                f"{partial_end_datetime.isoformat(timespec='seconds')}..."
            )

            try:
                partial_result = simulate_day(
                    conn=conn,
                    simulation_date=partial_date,
                    scale=config.scale,
                    rng=daily_rng,
                    annual_inflation=annual_inflation,
                    until_datetime=partial_end_datetime,
                )

                conn.commit()

            except Exception:
                conn.rollback()
                raise

            print(
                "Partial day completed: "
                f"sales={partial_result['sales']}, "
                f"purchase_orders="
                f"{partial_result['purchase_orders']}, "
                f"goods_receipts="
                f"{partial_result['goods_receipts']}, "
                f"returns={partial_result['returns']}."
            )

        # Historical-live continues indefinitely after backfill,
        # even when there were no complete historical days left.
        if config.mode == "historical_live":
            print()
            print("Switching to live simulation...")

            run_live_sales(
                conn=conn,
                scale=config.scale,
                random_seed=config.random_seed,
                live_profile=config.live_profile,
            )

    finally:
        conn.close()


if __name__ == "__main__":
    run_simulation()
