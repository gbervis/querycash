from datetime import datetime, timedelta
from decimal import Decimal
import random

from synthetic_database.simulation.prices import (
    MAX_LOSS_RATE,
    PRICE_REVIEW_RATE,
    calculate_new_product_price,
    find_active_product_prices,
    get_demand_adjustment,
    get_previous_supplier_cost,
    simulate_product_price_changes,
)


def test_demand_adjustment_for_strong_decline():
    adjustment = get_demand_adjustment(
        Decimal("70"),
        Decimal("100"),
    )

    assert adjustment == Decimal("-0.04")


def test_demand_adjustment_for_decline():
    adjustment = get_demand_adjustment(
        Decimal("85"),
        Decimal("100"),
    )

    assert adjustment == Decimal("-0.02")


def test_demand_adjustment_for_stable_demand():
    adjustment = get_demand_adjustment(
        Decimal("100"),
        Decimal("100"),
    )

    assert adjustment == Decimal("0.00")


def test_demand_adjustment_for_growth():
    adjustment = get_demand_adjustment(
        Decimal("115"),
        Decimal("100"),
    )

    assert adjustment == Decimal("0.02")


def test_demand_adjustment_for_strong_growth():
    adjustment = get_demand_adjustment(
        Decimal("130"),
        Decimal("100"),
    )

    assert adjustment == Decimal("0.04")


def test_demand_adjustment_is_neutral_without_previous_sales():
    adjustment = get_demand_adjustment(
        Decimal("20"),
        Decimal("0"),
    )

    assert adjustment == Decimal("0.00")


def test_price_calculation_is_reproducible():
    first_rng = random.Random(42)
    second_rng = random.Random(42)

    first_price = calculate_new_product_price(
        current_price=Decimal("100.00"),
        current_cost=Decimal("80.00"),
        previous_cost=Decimal("80.00"),
        demand_adjustment=Decimal("0.02"),
        rng=first_rng,
    )

    second_price = calculate_new_product_price(
        current_price=Decimal("100.00"),
        current_cost=Decimal("80.00"),
        previous_cost=Decimal("80.00"),
        demand_adjustment=Decimal("0.02"),
        rng=second_rng,
    )

    assert first_price == second_price


def test_supplier_cost_increase_pushes_price_up():
    new_price = calculate_new_product_price(
        current_price=Decimal("100.00"),
        current_cost=Decimal("84.00"),
        previous_cost=Decimal("80.00"),
        demand_adjustment=Decimal("0.00"),
        rng=random.Random(42),
    )

    assert new_price > Decimal("100.00")


def test_supplier_cost_decrease_pushes_price_down():
    new_price = calculate_new_product_price(
        current_price=Decimal("100.00"),
        current_cost=Decimal("76.00"),
        previous_cost=Decimal("80.00"),
        demand_adjustment=Decimal("0.00"),
        rng=random.Random(42),
    )

    assert new_price < Decimal("100.00")


def test_stable_supplier_cost_has_no_cost_pressure():
    first_price = calculate_new_product_price(
        current_price=Decimal("100.00"),
        current_cost=Decimal("80.00"),
        previous_cost=Decimal("80.00"),
        demand_adjustment=Decimal("0.00"),
        rng=random.Random(42),
    )

    second_price = calculate_new_product_price(
        current_price=Decimal("100.00"),
        current_cost=Decimal("80.00"),
        previous_cost=None,
        demand_adjustment=Decimal("0.00"),
        rng=random.Random(42),
    )

    assert first_price == second_price


def test_price_never_exceeds_maximum_allowed_loss():
    current_price = Decimal("90.00")
    current_cost = Decimal("100.00")

    new_price = calculate_new_product_price(
        current_price=current_price,
        current_cost=current_cost,
        previous_cost=Decimal("100.00"),
        demand_adjustment=Decimal("-0.04"),
        rng=random.Random(42),
    )

    minimum_price = (
        current_cost
        * (Decimal("1.00") - MAX_LOSS_RATE)
    ).quantize(Decimal("0.01"))

    assert new_price >= minimum_price
    assert new_price == Decimal("97.00")


def test_find_active_product_prices(
    db_connection,
    next_simulation_month,
):
    effective_datetime = next_simulation_month.replace(
        hour=7
    )

    products = find_active_product_prices(
        db_connection,
        effective_datetime,
    )

    assert products

    (
        product_id,
        price,
        price_valid_from,
        cost,
        cost_valid_from,
    ) = products[0]

    assert product_id is not None
    assert price > 0
    assert price_valid_from is not None
    assert cost > 0
    assert cost_valid_from is not None


def test_previous_supplier_cost_can_be_retrieved(
    db_connection,
):
    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                product_id,
                supplier_id,
                unit_cost,
                valid_from
            FROM product_suppliers
            WHERE valid_to IS NULL
            ORDER BY product_id, supplier_id
            LIMIT 1
            """
        )

        row = cur.fetchone()

    assert row is not None

    (
        product_id,
        supplier_id,
        original_cost,
        original_valid_from,
    ) = row

    new_valid_from = original_valid_from + timedelta(days=1)
    new_cost = original_cost + Decimal("0.01")

    with db_connection.cursor() as cur:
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
                new_valid_from,
            ),
        )

    previous_cost = get_previous_supplier_cost(
        db_connection,
        product_id,
        new_valid_from,
    )

    assert previous_cost == original_cost

def test_simulate_product_price_changes(
    db_connection,
    next_simulation_month,
):
    effective_datetime = next_simulation_month.replace(
        hour=7
    )

    products_before = find_active_product_prices(
        db_connection,
        effective_datetime,
    )

    active_count = len(products_before)

    changes = simulate_product_price_changes(
        conn=db_connection,
        effective_datetime=effective_datetime,
        rng=random.Random(42),
    )

    expected_review_count = max(
        1,
        round(
            active_count
            * PRICE_REVIEW_RATE
        ),
    )

    assert 0 <= changes <= expected_review_count

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_prices
            WHERE valid_from = %s
              AND valid_to IS NULL
            """,
            (effective_datetime,),
        )

        new_versions = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_prices
            WHERE valid_to = %s
            """,
            (effective_datetime,),
        )

        closed_versions = cur.fetchone()[0]

    assert new_versions == changes
    assert closed_versions == changes


def test_price_simulation_preserves_active_price_count(
    db_connection,
    next_simulation_month,
):
    effective_datetime = next_simulation_month.replace(
        hour=7
    )

    active_before = len(
        find_active_product_prices(
            db_connection,
            effective_datetime,
        )
    )

    simulate_product_price_changes(
        conn=db_connection,
        effective_datetime=effective_datetime,
        rng=random.Random(42),
    )

    active_after = len(
        find_active_product_prices(
            db_connection,
            effective_datetime,
        )
    )

    assert active_after == active_before