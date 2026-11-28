from datetime import date, datetime, time, timedelta
import random

import psycopg

from tqdm import tqdm

from synthetic_database.simulation.prices import (
    simulate_product_price_changes,
)
from synthetic_database.simulation.procurement import (
    create_purchase_orders,
    generate_purchase_order_time,
)
from synthetic_database.simulation.receipts import (
    RECEIPT_TIME,
    receive_due_purchase_orders,
)
from synthetic_database.simulation.sales import (
    simulate_sales_day,
)
from synthetic_database.simulation.returns import (
    simulate_returns_day,
)
from synthetic_database.simulation.supplier_costs import (
    get_annual_inflation,
    simulate_supplier_cost_changes,
)

from synthetic_database.simulation.customers import (
    LOYALTY_REVIEW_MONTHS,
    simulate_customer_changes,
    simulate_loyalty_tier_review,
)

from synthetic_database.simulation.employees import (
    simulate_employee_changes,
)

from synthetic_database.simulation.stores import (
    simulate_store_openings
)

from synthetic_database.simulation.run_tracking import (
    update_simulation_checkpoint,
)

SUNDAY = 6

def get_daily_seed(
    random_seed: int,
    simulation_date: date,
) -> int:
    """Return a deterministic random seed for a simulation date."""

    return (
        random_seed * 10_000_000
        + simulation_date.toordinal()
    )

def get_yearly_seed(
    random_seed: int,
    year: int,
) -> int:
    """Return a deterministic random seed for a simulation year."""

    return (
        random_seed * 10_000
        + year
    )

def is_first_business_day_of_month(
    simulation_date: date,
) -> bool:
    """Return whether the date is the first business day of the month."""

    first_day = simulation_date.replace(day=1)

    while first_day.weekday() == SUNDAY:
        first_day += timedelta(days=1)

    return simulation_date == first_day

def is_event_within_window(
    simulation_date: date,
    event_time: time,
    from_datetime: datetime | None = None,
    until_datetime: datetime | None = None,
) -> bool:
    """Return whether a scheduled event falls inside the simulation window."""

    event_datetime = datetime.combine(
        simulation_date,
        event_time,
    )

    if (
        from_datetime is not None
        and event_datetime <= from_datetime
    ):
        return False

    if (
        until_datetime is not None
        and event_datetime > until_datetime
    ):
        return False

    return True

def simulate_day(
    conn: psycopg.Connection,
    simulation_date: date,
    scale: str,
    rng: random.Random,
    annual_inflation: float,
    from_datetime: datetime | None = None,
    until_datetime: datetime | None = None,
) -> dict:
    if simulation_date.weekday() == SUNDAY:
        return {
            "date": simulation_date,
            "supplier_cost_changes": 0,
            "product_price_changes": 0,
            "new_customers": 0,
            "inactive_customers": 0,
            "goods_receipts": 0,
            "sales": 0,
            "returns": 0,
            "purchase_orders": 0,
            "silver_upgrades": 0,
            "gold_upgrades": 0,
            "employee_departures": 0,
            "employee_replacement_hires": 0,
            "employee_promotions": 0,
            "employee_growth_hires": 0,
            "stores_opened": 0,
        }

    stores_opened = simulate_store_openings(
        conn=conn,
        rng=rng,
        simulation_date=simulation_date,
    )

    
    supplier_cost_changes = 0
    product_price_changes = 0
    new_customers = 0
    inactive_customers = 0
    silver_upgrades = 0
    gold_upgrades = 0
    employee_departures = 0
    employee_replacement_hires = 0
    employee_promotions = 0
    employee_growth_hires = 0

    if is_first_business_day_of_month(simulation_date):
        if is_event_within_window(
            simulation_date,
            time.min,
            from_datetime,
            until_datetime,
        ):
            supplier_cost_changes = simulate_supplier_cost_changes(
                conn=conn,
                effective_datetime=datetime.combine(
                    simulation_date,
                    time.min,
                ),
                annual_inflation=annual_inflation,
                rng=rng,
            )
    
        if is_event_within_window(
            simulation_date,
            time(hour=7),
            from_datetime,
            until_datetime,
        ):
            product_price_changes = simulate_product_price_changes(
                conn=conn,
                effective_datetime=datetime.combine(
                    simulation_date,
                    time(hour=7),
                ),
                rng=rng,
            )
    
        if is_event_within_window(
            simulation_date,
            time(hour=8),
            from_datetime,
            until_datetime,
        ):
            customer_changes = simulate_customer_changes(
                conn=conn,
                effective_datetime=datetime.combine(
                    simulation_date,
                    time(hour=8),
                ),
                scale=scale,
                rng=rng,
            )
    
            new_customers = customer_changes["new_customers"]
            inactive_customers = customer_changes["inactive_customers"]
    
        if (
            simulation_date.month in LOYALTY_REVIEW_MONTHS
            and is_event_within_window(
                simulation_date,
                time(hour=9),
                from_datetime,
                until_datetime,
            )
        ):
            loyalty_changes = simulate_loyalty_tier_review(
                conn=conn,
                effective_datetime=datetime.combine(
                    simulation_date,
                    time(hour=9),
                ),
            )
    
            silver_upgrades = loyalty_changes["silver_upgrades"]
            gold_upgrades = loyalty_changes["gold_upgrades"]
    
        if is_event_within_window(
            simulation_date,
            time(hour=10),
            from_datetime,
            until_datetime,
        ):
            employee_changes = simulate_employee_changes(
                conn=conn,
                rng=rng,
                scale=scale,
                event_datetime=datetime.combine(
                    simulation_date,
                    time(hour=10),
                ),
            )
    
            employee_departures = employee_changes["departures"]
            employee_replacement_hires = employee_changes[
                "replacement_hires"
            ]
            employee_promotions = employee_changes[
                "internal_promotions"
            ]
            employee_growth_hires = employee_changes[
                "growth_hires"
            ]
    
    goods_receipt_ids = []
    
    if is_event_within_window(
        simulation_date,
        RECEIPT_TIME,
        from_datetime,
        until_datetime,
    ):
        goods_receipt_ids = receive_due_purchase_orders(
            conn,
            simulation_date,
        )

    simulation_datetime = datetime.combine(
        simulation_date,
        time.min,
    )

    sales_count = simulate_sales_day(
        conn,
        simulation_datetime,
        rng,
        scale,
        from_datetime=from_datetime,
        until_datetime=until_datetime,
    )
    
    returns_count = simulate_returns_day(
        conn,
        simulation_date,
        rng,
        from_datetime=from_datetime,
        until_datetime=until_datetime,
    )

    purchase_order_ids = []
    
    purchase_order_datetime = generate_purchase_order_time(
        simulation_date,
        rng,
    )
    
    purchase_order_is_in_window = (
        (from_datetime is None or purchase_order_datetime > from_datetime)
        and (
            until_datetime is None
            or purchase_order_datetime <= until_datetime
        )
    )
    
    if purchase_order_is_in_window:
        purchase_order_ids = create_purchase_orders(
            conn,
            simulation_date,
            rng,
        )

    return {
        "date": simulation_date,
        "supplier_cost_changes": supplier_cost_changes,
        "product_price_changes": product_price_changes,
        "new_customers": new_customers,
        "inactive_customers": inactive_customers,
        "goods_receipts": len(goods_receipt_ids),
        "sales": sales_count,
        "returns": returns_count,
        "purchase_orders": len(purchase_order_ids),
        "silver_upgrades": silver_upgrades,
        "gold_upgrades": gold_upgrades,
        "employee_departures": employee_departures,
        "employee_replacement_hires": employee_replacement_hires,
        "employee_promotions": employee_promotions,
        "employee_growth_hires": employee_growth_hires,
        "stores_opened": stores_opened,
    }


def simulate_date_range(
    conn: psycopg.Connection,
    start_date: date,
    end_date: date,
    scale: str,
    random_seed: int,
    run_id: int,
    commit_daily: bool = True,
) -> list[dict]:
    """
    Simulate business activity over a date range.
    """

    if end_date < start_date:
        raise ValueError(
            "end_date must be greater than or equal to start_date"
        )

    annual_inflation_by_year = {}

    results = []
    current_date = start_date

    total_days = (end_date - start_date).days + 1

    with tqdm(
        total=total_days,
        desc="Simulating business activity",
        unit="day",
    ) as progress:
        while current_date <= end_date:
            daily_rng = random.Random(
                    get_daily_seed(
                        random_seed,
                        current_date,
                    )
                )

            if current_date.year not in annual_inflation_by_year:
                yearly_rng = random.Random(
                    get_yearly_seed(
                        random_seed,
                        current_date.year,
                    )
                )
            
                annual_inflation_by_year[current_date.year] = (
                    get_annual_inflation(yearly_rng)
                )

            result = simulate_day(
                conn=conn,
                simulation_date=current_date,
                scale=scale,
                rng=daily_rng,
                annual_inflation=(
                    annual_inflation_by_year[current_date.year]
                ),
            )

            results.append(result)
            
            update_simulation_checkpoint(
                conn=conn,
                run_id=run_id,
                completed_date=current_date,
            )

            if commit_daily:
                conn.commit()

            progress.set_postfix(
                date=current_date.isoformat()
            )
            progress.update(1)

            current_date += timedelta(days=1)

    return results
