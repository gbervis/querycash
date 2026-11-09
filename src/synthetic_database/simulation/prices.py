from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import random

import psycopg


PRICE_REVIEW_RATE = 0.05

MAX_LOSS_RATE = Decimal("0.03")
MAX_PRICE_CHANGE_RATE = Decimal("0.10")

MIN_COMMERCIAL_ADJUSTMENT = -0.03
MAX_COMMERCIAL_ADJUSTMENT = 0.03


def get_demand_adjustment(
    recent_quantity: Decimal,
    previous_quantity: Decimal,
) -> Decimal:
    """Return the pricing adjustment associated with recent demand."""

    if previous_quantity <= 0:
        return Decimal("0.00")

    demand_ratio = recent_quantity / previous_quantity

    if demand_ratio < Decimal("0.80"):
        return Decimal("-0.04")

    if demand_ratio < Decimal("0.90"):
        return Decimal("-0.02")

    if demand_ratio <= Decimal("1.10"):
        return Decimal("0.00")

    if demand_ratio <= Decimal("1.20"):
        return Decimal("0.02")

    return Decimal("0.04")


def get_product_demand(
    conn: psycopg.Connection,
    product_id: int,
    effective_datetime: datetime,
) -> tuple[Decimal, Decimal] | None:
    """
    Return quantities sold during the last 30 days and the
    preceding 30 days.

    Demand is neutral when 60 days of simulation history
    are not available.
    """

    history_start = effective_datetime - timedelta(days=60)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT MIN(sale_datetime)
            FROM sales
            """
        )

        first_sale_datetime = cur.fetchone()[0]

        if (
            first_sale_datetime is None
            or first_sale_datetime > history_start
        ):
            return None

        recent_start = effective_datetime - timedelta(days=30)

        cur.execute(
            """
            SELECT
                COALESCE(
                    SUM(
                        CASE
                            WHEN s.sale_datetime >= %s
                            THEN si.quantity
                            ELSE 0
                        END
                    ),
                    0
                ),
                COALESCE(
                    SUM(
                        CASE
                            WHEN s.sale_datetime >= %s
                             AND s.sale_datetime < %s
                            THEN si.quantity
                            ELSE 0
                        END
                    ),
                    0
                )
            FROM sale_items AS si
            JOIN sales AS s
                ON s.sale_id = si.sale_id
            WHERE si.product_id = %s
              AND s.sale_datetime >= %s
              AND s.sale_datetime < %s
            """,
            (
                recent_start,
                history_start,
                recent_start,
                product_id,
                history_start,
                effective_datetime,
            ),
        )

        recent_quantity, previous_quantity = cur.fetchone()

    return recent_quantity, previous_quantity


def get_previous_supplier_cost(
    conn: psycopg.Connection,
    product_id: int,
    current_cost_valid_from: datetime,
) -> Decimal | None:
    """Return the supplier cost immediately preceding the current cost."""

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT unit_cost
            FROM product_suppliers
            WHERE product_id = %s
              AND valid_from < %s
            ORDER BY valid_from DESC
            LIMIT 1
            """,
            (
                product_id,
                current_cost_valid_from,
            ),
        )

        row = cur.fetchone()

    if row is None:
        return None

    return row[0]


def calculate_new_product_price(
    current_price: Decimal,
    current_cost: Decimal,
    previous_cost: Decimal | None,
    demand_adjustment: Decimal,
    rng: random.Random,
) -> Decimal:
    """Calculate a proposed new retail price."""

    if previous_cost is None or previous_cost <= 0:
        cost_adjustment = Decimal("0.00")
    else:
        cost_adjustment = (
            current_cost - previous_cost
        ) / previous_cost

    commercial_adjustment = Decimal(
        str(
            rng.triangular(
                MIN_COMMERCIAL_ADJUSTMENT,
                MAX_COMMERCIAL_ADJUSTMENT,
                0.0,
            )
        )
    )

    total_adjustment = (
        cost_adjustment
        + demand_adjustment
        + commercial_adjustment
    )

    total_adjustment = max(
        -MAX_PRICE_CHANGE_RATE,
        min(
            MAX_PRICE_CHANGE_RATE,
            total_adjustment,
        ),
    )

    proposed_price = (
        current_price
        * (Decimal("1.00") + total_adjustment)
    )

    minimum_price = (
        current_cost
        * (Decimal("1.00") - MAX_LOSS_RATE)
    )

    final_price = max(
        proposed_price,
        minimum_price,
    )

    return final_price.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def find_active_product_prices(
    conn: psycopg.Connection,
    effective_datetime: datetime,
) -> list[
    tuple[
        int,
        Decimal,
        datetime,
        Decimal,
        datetime,
    ]
]:
    """
    Return active products with their retail price,
    price start date, supplier cost, and cost start date.
    """

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                pp.product_id,
                pp.price,
                pp.valid_from,
                ps.unit_cost,
                ps.valid_from
            FROM product_prices AS pp
            JOIN product_suppliers AS ps
                ON ps.product_id = pp.product_id
            WHERE pp.valid_from <= %s
              AND (
                  pp.valid_to IS NULL
                  OR pp.valid_to > %s
              )
              AND ps.valid_from <= %s
              AND (
                  ps.valid_to IS NULL
                  OR ps.valid_to > %s
              )
            ORDER BY pp.product_id
            """,
            (
                effective_datetime,
                effective_datetime,
                effective_datetime,
                effective_datetime,
            ),
        )

        return cur.fetchall()


def simulate_product_price_changes(
    conn: psycopg.Connection,
    effective_datetime: datetime,
    rng: random.Random,
) -> int:
    """Simulate one monthly retail price review."""

    products = find_active_product_prices(
        conn,
        effective_datetime,
    )

    if not products:
        return 0

    review_count = max(
        1,
        round(
            len(products)
            * PRICE_REVIEW_RATE
        ),
    )

    selected_products = rng.sample(
        products,
        k=min(review_count, len(products)),
    )

    changes = 0

    with conn.cursor() as cur:
        for (
            product_id,
            current_price,
            current_price_valid_from,
            current_cost,
            current_cost_valid_from,
        ) in selected_products:

            if (
                current_cost_valid_from
                > current_price_valid_from
            ):
                previous_cost = get_previous_supplier_cost(
                    conn,
                    product_id,
                    current_cost_valid_from,
                )
            else:
                previous_cost = current_cost

            demand = get_product_demand(
                conn,
                product_id,
                effective_datetime,
            )

            if demand is None:
                demand_adjustment = Decimal("0.00")
            else:
                recent_quantity, previous_quantity = demand

                demand_adjustment = get_demand_adjustment(
                    recent_quantity,
                    previous_quantity,
                )

            new_price = calculate_new_product_price(
                current_price,
                current_cost,
                previous_cost,
                demand_adjustment,
                rng,
            )

            if new_price == current_price:
                continue

            cur.execute(
                """
                SELECT change_product_price(
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    product_id,
                    new_price,
                    effective_datetime,
                ),
            )

            changes += 1

    return changes
