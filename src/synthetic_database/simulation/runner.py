"""Synthetic business simulation orchestration.

runner.py
    │
    ├── receipts.py
    │     └── determines which purchase orders are due for receipt
    │
    ├── sales.py
    │     └── generates sales activity
    │
    └── procurement.py
          ├── identifies replenishment requirements
          ├── groups requirements
          └── creates purchase orders
"""

from datetime import date, datetime, time, timedelta
import random

import psycopg

from synthetic_database.simulation.procurement import (
    create_purchase_orders,
)
from synthetic_database.simulation.receipts import (
    receive_due_purchase_orders,
)
from synthetic_database.simulation.sales import (
    simulate_sales_day,
)

from synthetic_database.simulation.returns import (
    simulate_returns_day,
)


SUNDAY = 6


def simulate_day(
    conn: psycopg.Connection,
    simulation_date: date,
    scale: str,
    rng: random.Random,
) -> dict:
    if simulation_date.weekday() == SUNDAY:
        return {
            "date": simulation_date,
            "goods_receipts": 0,
            "sales": 0,
            "returns": 0,
            "purchase_orders": 0,
        }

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
    )

    returns_count = simulate_returns_day(
        conn,
        simulation_date,
        rng,
    )

    purchase_order_ids = create_purchase_orders(
        conn,
        simulation_date,
        rng,
    )

    return {
        "date": simulation_date,
        "goods_receipts": len(goods_receipt_ids),
        "sales": sales_count,
        "returns": returns_count,
        "purchase_orders": len(purchase_order_ids),
    }


def simulate_date_range(
    conn: psycopg.Connection,
    start_date: date,
    end_date: date,
    scale: str,
    random_seed: int,
) -> list[dict]:
    """
    Simulate business activity over a date range.
    """

    if end_date < start_date:
        raise ValueError(
            "end_date must be greater than or equal to start_date"
        )

    rng = random.Random(random_seed)

    results = []
    current_date = start_date

    while current_date <= end_date:
        result = simulate_day(
            conn,
            current_date,
            scale,
            rng,
        )

        results.append(result)

        current_date += timedelta(days=1)

    return results