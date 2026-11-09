from datetime import datetime
from decimal import Decimal
import random

import pytest

from synthetic_database.simulation.supplier_costs import (
    SUPPLIER_COST_REVIEW_RATE,
    calculate_new_supplier_cost,
    find_active_product_suppliers,
    get_monthly_inflation,
    simulate_supplier_cost_changes,
)


def test_monthly_inflation_compounds_to_annual_rate():
    annual_inflation = 0.03

    monthly_inflation = get_monthly_inflation(
        annual_inflation
    )

    compounded_annual = (
        (1 + monthly_inflation) ** 12
    ) - 1

    assert compounded_annual == pytest.approx(
        annual_inflation
    )


def test_calculate_new_supplier_cost_is_reproducible():
    current_cost = Decimal("10.00")
    monthly_inflation = get_monthly_inflation(0.03)

    first_rng = random.Random(42)
    second_rng = random.Random(42)

    first_cost = calculate_new_supplier_cost(
        current_cost,
        monthly_inflation,
        first_rng,
    )

    second_cost = calculate_new_supplier_cost(
        current_cost,
        monthly_inflation,
        second_rng,
    )

    assert first_cost == second_cost
    assert first_cost > Decimal("0.00")


def test_find_active_product_suppliers(
    db_connection,
):
    relationships = find_active_product_suppliers(
        db_connection
    )

    assert relationships

    product_id, supplier_id, unit_cost = relationships[0]

    assert product_id is not None
    assert supplier_id is not None
    assert unit_cost > 0


def test_simulate_supplier_cost_changes(
    db_connection,
    next_simulation_month,
):
    relationships_before = find_active_product_suppliers(
        db_connection
    )

    active_count = len(relationships_before)

    effective_datetime = next_simulation_month.replace(
        hour=7
    )

    rng = random.Random(42)

    changes = simulate_supplier_cost_changes(
        conn=db_connection,
        effective_datetime=effective_datetime,
        annual_inflation=0.03,
        rng=rng,
    )

    expected_review_count = max(
        1,
        round(
            active_count
            * SUPPLIER_COST_REVIEW_RATE
        ),
    )

    # Some reviewed costs may remain unchanged after
    # rounding, so actual changes cannot exceed the
    # number selected for review.
    assert 0 < changes <= expected_review_count

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_suppliers
            WHERE valid_from = %s
              AND valid_to IS NULL
            """,
            (effective_datetime,),
        )

        new_versions = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_suppliers
            WHERE valid_to = %s
            """,
            (effective_datetime,),
        )

        closed_versions = cur.fetchone()[0]

    assert new_versions == changes
    assert closed_versions == changes


def test_supplier_cost_simulation_preserves_active_relationship_count(
    db_connection,
    next_simulation_month,
):
    active_before = len(
        find_active_product_suppliers(db_connection)
    )

    effective_datetime = next_simulation_month.replace(
        hour=7
    )

    simulate_supplier_cost_changes(
        conn=db_connection,
        effective_datetime=effective_datetime,
        annual_inflation=0.03,
        rng=random.Random(42),
    )

    active_after = len(
        find_active_product_suppliers(db_connection)
    )

    assert active_after == active_before
