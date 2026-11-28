"""Synthetic sales activity generation.

Simulation flow:

    simulate_sale()
        |
        +-- selects a store
        +-- selects an employee
        +-- selects products
        +-- generates quantities
        +-- selects loyalty membership
        +-- selects payment method
        |
        v
    record_sale()
        |
        +-- determines valid prices
        +-- creates the sale
        +-- creates sale items
        +-- updates inventory
        +-- creates inventory movements
        +-- calculates the final total

Python simulates the business event, while PostgreSQL executes and protects
the transactional operation.
"""

import random
from dataclasses import dataclass
from datetime import datetime, timedelta

import psycopg
from psycopg.types.json import Jsonb

PAYMENT_METHODS = ("CARD", "CASH", "MOBILE")

MIN_BASKET_SIZE = 1
MAX_BASKET_SIZE = 10

MIN_ITEM_QUANTITY = 1
MAX_ITEM_QUANTITY = 4

STORE_OPEN_HOUR = 8
STORE_CLOSE_HOUR = 22

CONTINUOUS_MIN_SALES_PER_HOUR = 30.0

PAYDAY_MULTIPLIER = 1.15
PAYDAYS = {15, 30}

DAILY_SALES_BY_FORMAT = {
    "Convenience": 50,
    "Medium Supermarket": 150,
    "Large Supermarket": 300,
}

WEEKDAY_SALES_MULTIPLIERS = {
    0: 0.90,  # Monday
    1: 0.85,  # Tuesday
    2: 0.90,  # Wednesday
    3: 1.00,  # Thursday
    4: 1.15,  # Friday
    5: 1.30,  # Saturday
    6: 0.00,  # Sunday
}

MONTHLY_SALES_MULTIPLIERS = {
    1: 0.90,
    2: 0.90,
    3: 0.95,
    4: 1.00,
    5: 1.00,
    6: 1.05,
    7: 1.05,
    8: 1.00,
    9: 1.00,
    10: 1.05,
    11: 1.10,
    12: 1.25,
}

SCALE_MULTIPLIERS = {
    "small": 0.1,
    "medium": 1.0,
    "large": 5.0,
}

SALES_STD_RATIO = 0.15

WEEKDAY_HOUR_WEIGHTS = {
    8: 1,
    9: 1,
    10: 2,
    11: 2,
    12: 3,
    13: 3,
    14: 2,
    15: 2,
    16: 2,
    17: 4,
    18: 4,
    19: 4,
    20: 2,
    21: 2,
}

SATURDAY_HOUR_WEIGHTS = {
    8: 1,
    9: 1,
    10: 4,
    11: 4,
    12: 4,
    13: 4,
    14: 3,
    15: 3,
    16: 3,
    17: 3,
    18: 3,
    19: 3,
    20: 1,
    21: 1,
}

@dataclass
class SalesContext:
    """Reusable database state for sales generated within one day."""

    employee_ids_by_store: dict[int, list[int]]
    product_ids_by_store: dict[int, list[int]]
    loyalty_card_ids: list[int]

def load_sales_context(
    conn: psycopg.Connection,
    simulation_date: datetime,
    store_ids: list[int],
) -> SalesContext:
    """Load reusable database state for one simulated sales day."""

    employee_ids_by_store = {
        store_id: []
        for store_id in store_ids
    }
    product_ids_by_store = {
        store_id: []
        for store_id in store_ids
    }

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                store_id,
                employee_id
            FROM employees
            WHERE store_id = ANY(%s)
              AND is_active = true
            ORDER BY store_id, employee_id;
            """,
            (store_ids,),
        )

        for store_id, employee_id in cursor.fetchall():
            employee_ids_by_store[store_id].append(
                employee_id
            )

        cursor.execute(
            """
            SELECT
                i.store_id,
                i.product_id
            FROM inventory AS i
            JOIN products AS p
                ON p.product_id = i.product_id
            WHERE i.store_id = ANY(%s)
              AND p.is_active = true
              AND EXISTS (
                  SELECT 1
                  FROM product_prices AS pp
                  WHERE pp.product_id = i.product_id
                    AND pp.valid_from <= %s
                    AND (
                        pp.valid_to IS NULL
                        OR pp.valid_to > %s
                    )
              )
            ORDER BY i.store_id, i.product_id;
            """,
            (
                store_ids,
                simulation_date,
                simulation_date,
            ),
        )

        for store_id, product_id in cursor.fetchall():
            product_ids_by_store[store_id].append(
                product_id
            )

        cursor.execute(
            """
            SELECT card_id
            FROM loyalty_cards
            WHERE is_active = true
            ORDER BY card_id;
            """
        )

        loyalty_card_ids = [
            row[0]
            for row in cursor.fetchall()
        ]

    return SalesContext(
        employee_ids_by_store=employee_ids_by_store,
        product_ids_by_store=product_ids_by_store,
        loyalty_card_ids=loyalty_card_ids,
    )

def generate_sale_time(
    simulation_date: datetime,
    rng: random.Random,
) -> datetime:
    """Generate a sale time based on the simulated day of week."""

    weights = (
        SATURDAY_HOUR_WEIGHTS
        if simulation_date.weekday() == 5
        else WEEKDAY_HOUR_WEIGHTS
    )

    hours = list(weights)

    hour = rng.choices(
        hours,
        weights=[weights[h] for h in hours],
        k=1,
    )[0]

    return simulation_date.replace(
        hour=hour,
        minute=rng.randrange(60),
        second=rng.randrange(60),
        microsecond=0,
    )


def simulate_sale(
    conn: psycopg.Connection,
    sale_datetime: datetime,
    rng: random.Random,
    store_id: int | None = None,
    context: SalesContext | None = None,
) -> int:
    """Generate and record one synthetic sale."""

    with conn.cursor() as cursor:
        if store_id is None:
            cursor.execute(
                """
                SELECT DISTINCT s.store_id
                FROM stores AS s
                JOIN employees AS e
                    ON e.store_id = s.store_id
                WHERE s.is_active = true
                  AND e.is_active = true;
                """
            )

            store_ids = [
                row[0]
                for row in cursor.fetchall()
            ]

            if not store_ids:
                raise RuntimeError(
                    "No active stores available for sales"
                )

            store_id = rng.choice(store_ids)

        if context is not None:
            employee_ids = context.employee_ids_by_store[
                store_id
            ]
        else:
            # Select an active employee from the chosen store.
            cursor.execute(
                """
                SELECT employee_id
                FROM employees
                WHERE store_id = %s
                  AND is_active = true;
                """,
                (store_id,),
            )

            employee_ids = [
                row[0]
                for row in cursor.fetchall()
            ]

        if not employee_ids:
            raise RuntimeError(
                f"No active employees available at store {store_id}"
            )

        employee_id = rng.choice(employee_ids)

        if context is not None:
            product_ids = context.product_ids_by_store[
                store_id
            ]
        else:
            # Select products currently stocked by the store.
            cursor.execute(
                """
                SELECT i.product_id
                FROM inventory AS i
                JOIN products AS p
                    ON p.product_id = i.product_id
                WHERE i.store_id = %s
                  AND p.is_active = true
                  AND EXISTS (
                      SELECT 1
                      FROM product_prices AS pp
                      WHERE pp.product_id = i.product_id
                        AND pp.valid_from <= %s
                        AND (
                            pp.valid_to IS NULL
                            OR pp.valid_to > %s
                        )
                  );
                """,
                (
                    store_id,
                    sale_datetime,
                    sale_datetime,
                ),
            )

            product_ids = [
                row[0]
                for row in cursor.fetchall()
            ]

        if not product_ids:
            raise RuntimeError(
                f"No products available at store {store_id}"
            )

        basket_size = rng.randint(
            MIN_BASKET_SIZE,
            min(
                MAX_BASKET_SIZE,
                len(product_ids),
            ),
        )

        selected_products = rng.sample(
            product_ids,
            basket_size,
        )

        items = [
            {
                "product_id": product_id,
                "quantity": rng.randint(
                    MIN_ITEM_QUANTITY,
                    MAX_ITEM_QUANTITY,
                ),
            }
            for product_id in selected_products
        ]

        # Some sales are associated with a loyalty member.
        loyalty_card_id = None

        if rng.random() < 0.5:
            if context is not None:
                loyalty_cards = context.loyalty_card_ids
            else:
                cursor.execute(
                    """
                    SELECT card_id
                    FROM loyalty_cards
                    WHERE is_active = true;
                    """
                )

                loyalty_cards = [
                    row[0]
                    for row in cursor.fetchall()
                ]

            if loyalty_cards:
                loyalty_card_id = rng.choice(
                    loyalty_cards
                )

        payment_method = rng.choice(
            PAYMENT_METHODS
        )

        cursor.execute(
            """
            SELECT record_sale(
                %s,
                %s,
                %s,
                %s,
                %s,
                %s
            );
            """,
            (
                store_id,
                loyalty_card_id,
                employee_id,
                sale_datetime,
                payment_method,
                Jsonb(items),
            ),
        )

        return cursor.fetchone()[0]

def get_sales_demand_multiplier(
    simulation_date: datetime,
) -> float:
    """Return the demand multiplier for a simulated date."""

    weekday_multiplier = WEEKDAY_SALES_MULTIPLIERS[
        simulation_date.weekday()
    ]

    monthly_multiplier = MONTHLY_SALES_MULTIPLIERS[
        simulation_date.month
    ]

    payday_multiplier = (
        PAYDAY_MULTIPLIER
        if simulation_date.day in PAYDAYS
        else 1.0
    )

    return (
        weekday_multiplier
        * monthly_multiplier
        * payday_multiplier
    )

def get_live_sales_rate(
    simulation_datetime: datetime,
    store_format: str,
    scale: str = "medium",
    live_profile: str = "realistic",
) -> float:
    """Return the expected live sales rate per hour for a store."""

    if store_format not in DAILY_SALES_BY_FORMAT:
        raise ValueError(
            f"Unsupported store format: {store_format}"
        )

    if scale not in SCALE_MULTIPLIERS:
        raise ValueError(
            f"Unsupported simulation scale: {scale}"
        )

    if live_profile not in {"realistic", "continuous"}:
        raise ValueError(
            f"Unsupported live profile: {live_profile}"
        )

    weekday = simulation_datetime.weekday()
    hour = simulation_datetime.hour

    if weekday == 6 and live_profile == "realistic":
        return 0.0

    weights = (
        SATURDAY_HOUR_WEIGHTS
        if weekday == 5
        else WEEKDAY_HOUR_WEIGHTS
    )

    total_hour_weight = sum(weights.values())

    hour_weight = weights.get(hour, 0)

    if hour_weight == 0:
        if live_profile == "realistic":
            return 0.0

        hour_weight = 1

    if weekday == 6:
        weekday_multiplier = 1.0
    else:
        weekday_multiplier = WEEKDAY_SALES_MULTIPLIERS[weekday]

    monthly_multiplier = MONTHLY_SALES_MULTIPLIERS[
        simulation_datetime.month
    ]

    payday_multiplier = (
        PAYDAY_MULTIPLIER
        if simulation_datetime.day in PAYDAYS
        else 1.0
    )

    demand_multiplier = (
        weekday_multiplier
        * monthly_multiplier
        * payday_multiplier
    )

    expected_daily_sales = (
        DAILY_SALES_BY_FORMAT[store_format]
        * SCALE_MULTIPLIERS[scale]
        * demand_multiplier
    )

    sales_rate = (
        expected_daily_sales
        * hour_weight
        / total_hour_weight
    )
    
    if live_profile == "continuous":
        return max(
            sales_rate,
            CONTINUOUS_MIN_SALES_PER_HOUR,
        )
    
    return sales_rate
    
def simulate_sales_day(
    conn: psycopg.Connection,
    simulation_date: datetime,
    rng: random.Random,
    scale: str = "medium",
    from_datetime: datetime | None = None,
    until_datetime: datetime | None = None,
) -> int:
    """Generate synthetic sales activity within one simulated day."""

    if scale not in SCALE_MULTIPLIERS:
        raise ValueError(
            f"Unsupported simulation scale: {scale}"
        )

    # Stores are closed on Sundays.
    if simulation_date.weekday() == 6:
        return 0

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                store_id,
                store_format
            FROM stores
            WHERE is_active = true
              AND opening_date <= %s
            ORDER BY store_id;
            """,
            (simulation_date.date(),),
        )

        stores = cursor.fetchall()

    store_ids = [
        store_id
        for store_id, _ in stores
    ]

    sales_context = load_sales_context(
        conn=conn,
        simulation_date=simulation_date,
        store_ids=store_ids,
    )

    demand_multiplier = get_sales_demand_multiplier(
        simulation_date
    )

    total_sales = 0

    for store_id, store_format in stores:
        mean_sales = (
            DAILY_SALES_BY_FORMAT[store_format]
            * SCALE_MULTIPLIERS[scale]
            * demand_multiplier
        )

        std_sales = (
            mean_sales
            * SALES_STD_RATIO
        )

        number_of_sales = max(
            1,
            round(
                rng.gauss(
                    mean_sales,
                    std_sales,
                )
            ),
        )

        sale_times = sorted(
            generate_sale_time(
                simulation_date,
                rng,
            )
            for _ in range(number_of_sales)
        )

        if from_datetime is not None:
            sale_times = [
                sale_datetime
                for sale_datetime in sale_times
                if sale_datetime > from_datetime
            ]

        if until_datetime is not None:
            sale_times = [
                sale_datetime
                for sale_datetime in sale_times
                if sale_datetime <= until_datetime
            ]

        for sale_datetime in sale_times:
            simulate_sale(
                conn=conn,
                sale_datetime=sale_datetime,
                rng=rng,
                store_id=store_id,
                context=sales_context,
            )

            total_sales += 1

    return total_sales


def simulate_sales(
    conn: psycopg.Connection,
    start_datetime: datetime,
    end_datetime: datetime,
    rng: random.Random,
    scale: str = "medium",
) -> int:
    """Generate synthetic sales activity for a simulated date range."""

    if end_datetime < start_datetime:
        raise ValueError(
            "end_datetime must be greater than or equal to "
            "start_datetime"
        )

    current_date = start_datetime
    total_sales = 0

    while current_date.date() <= end_datetime.date():
        total_sales += simulate_sales_day(
            conn=conn,
            simulation_date=current_date,
            rng=rng,
            scale=scale,
        )

        current_date += timedelta(days=1)

    return total_sales
