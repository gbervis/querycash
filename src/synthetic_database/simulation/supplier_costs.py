from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import random

import psycopg


SUPPLIER_COST_REVIEW_RATE = 0.05

MIN_ANNUAL_INFLATION = 0.025
MAX_ANNUAL_INFLATION = 0.035

MIN_COST_SHOCK = -0.10
MAX_COST_SHOCK = 0.10


def get_annual_inflation(
    rng: random.Random,
) -> float:
    """Generate the annual inflation rate for a simulated year."""

    return rng.uniform(
        MIN_ANNUAL_INFLATION,
        MAX_ANNUAL_INFLATION,
    )


def get_monthly_inflation(
    annual_inflation: float,
) -> float:
    """Convert annual inflation into its monthly compounded rate."""

    return (1 + annual_inflation) ** (1 / 12) - 1


def calculate_new_supplier_cost(
    current_cost: Decimal,
    monthly_inflation: float,
    rng: random.Random,
) -> Decimal:
    """Calculate a new supplier cost."""

    shock = rng.triangular(
        MIN_COST_SHOCK,
        MAX_COST_SHOCK,
        0.0,
    )

    adjustment = (
        1
        + monthly_inflation
        + shock
    )

    new_cost = (
        current_cost
        * Decimal(str(adjustment))
    )

    return max(
        Decimal("0.01"),
        new_cost.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        ),
    )


def find_active_product_suppliers(
    conn: psycopg.Connection,
) -> list[tuple[int, int, Decimal]]:
    """Return all active product-supplier relationships."""

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                product_id,
                supplier_id,
                unit_cost
            FROM product_suppliers
            WHERE valid_to IS NULL
            ORDER BY product_id, supplier_id
            """
        )

        return cur.fetchall()


def simulate_supplier_cost_changes(
    conn: psycopg.Connection,
    effective_datetime: datetime,
    annual_inflation: float,
    rng: random.Random,
) -> int:
    """Simulate one monthly supplier cost review."""

    relationships = find_active_product_suppliers(conn)

    if not relationships:
        return 0

    review_count = max(
        1,
        round(
            len(relationships)
            * SUPPLIER_COST_REVIEW_RATE
        ),
    )

    selected_relationships = rng.sample(
        relationships,
        k=min(review_count, len(relationships)),
    )

    monthly_inflation = get_monthly_inflation(
        annual_inflation
    )

    changes = 0

    with conn.cursor() as cur:
        for (
            product_id,
            supplier_id,
            current_cost,
        ) in selected_relationships:

            new_cost = calculate_new_supplier_cost(
                current_cost,
                monthly_inflation,
                rng,
            )

            # A rounded calculation may occasionally produce
            # exactly the same cost. No historical version is
            # needed when nothing actually changed.
            if new_cost == current_cost:
                continue

            cur.execute(
                """
                SELECT change_supplier_cost(
                    %s,
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    product_id,
                    supplier_id,
                    new_cost,
                    effective_datetime,
                ),
            )

            changes += 1

    return changes
