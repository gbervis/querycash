"""Run the synthetic business simulation."""

from datetime import timedelta

from synthetic_database.db import get_connection
from synthetic_database.simulation.runner import (
    simulate_date_range,
)
from synthetic_database.simulation_config import (
    load_simulation_config,
)

from synthetic_database.simulation.run_tracking import (
    complete_simulation_run,
    create_simulation_run,
    fail_abandoned_simulation_runs,
    fail_simulation_run,
    get_last_completed_date,
)

DATABASE_USER = "business_app"

def run_simulation() -> None:
    """Run the configured synthetic business simulation."""

    config = load_simulation_config()

    if config.end_datetime is None:
        raise ValueError(
            "end_datetime must be configured before running "
            "the business simulation"
        )

    configured_start_date = config.start_datetime.date()
    end_date = config.end_datetime.date()

    conn = get_connection(DATABASE_USER)
    
    abandoned_runs = fail_abandoned_simulation_runs(conn)
    
    conn.commit()
    
    if abandoned_runs:
        print(
            f"Marked {abandoned_runs} abandoned "
            f"simulation run(s) as failed."
        )
    
    last_completed_date = get_last_completed_date(conn)
    
    if last_completed_date is None:
        start_date = configured_start_date + timedelta(days=1)
    else:
        start_date = max(
            configured_start_date,
            last_completed_date + timedelta(days=1),
        )

    if start_date > end_date:
        print(
            "Nothing to simulate. "
            f"Business activity is already simulated "
            f"through {last_completed_date}."
        )
        conn.close()
        return
    print(
        f"Running simulation from {start_date} "
        f"to {end_date} "
        f"(scale={config.scale}, seed={config.random_seed})"
    )

    run_id = None

    try:
        run_id = create_simulation_run(
            conn=conn,
            start_date=start_date,
            target_end_date=end_date,
        )
    
        conn.commit()
    
        results = simulate_date_range(
            conn=conn,
            start_date=start_date,
            end_date=end_date,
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
    
    finally:
        conn.close()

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
    print("Simulation completed successfully.")
    print(f"Days simulated: {len(results)}")
    print(f"Sales: {total_sales}")
    print(
        f"Purchase orders: {total_purchase_orders}"
    )
    print(
        f"Goods receipts: {total_goods_receipts}"
    )
    print(f"Returns: {total_returns}")


if __name__ == "__main__":
    run_simulation()
