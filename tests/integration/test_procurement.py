"""Integration tests for synthetic procurement simulation.

These tests verify the core procurement behavior, including reorder
detection, target stock calculation, requirement grouping, and purchase
order creation.

Tests run against the PostgreSQL database and are rolled back after each
test to preserve the initialized simulation state.
"""

import random
from datetime import date, datetime, timedelta
from psycopg.types.json import Jsonb

from synthetic_database.simulation.procurement import (
    TARGET_STOCK_MULTIPLIER,
    create_purchase_orders,
    find_reorder_requirements,
    group_reorder_requirements,
)


TEST_ORDER_DATE = date(2021, 1, 4)


def get_reorder_candidate(conn):
    """Return an inventory item with a valid supplier relationship."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                i.store_id,
                i.product_id,
                i.reorder_level,
                ps.supplier_id
            FROM inventory AS i
            JOIN stores AS s
                ON s.store_id = i.store_id
            JOIN products AS p
                ON p.product_id = i.product_id
            JOIN product_suppliers AS ps
                ON ps.product_id = i.product_id
            JOIN suppliers AS sup
                ON sup.supplier_id = ps.supplier_id
            WHERE i.reorder_level > 0
              AND s.is_active = true
              AND p.is_active = true
              AND sup.is_active = true
              AND ps.valid_from <= %s
              AND (
                  ps.valid_to IS NULL
                  OR ps.valid_to > %s
              )
            ORDER BY i.store_id, i.product_id
            LIMIT 1;
            """,
            (
                TEST_ORDER_DATE,
                TEST_ORDER_DATE,
            ),
        )

        row = cursor.fetchone()

    if row is None:
        raise RuntimeError(
            "No valid procurement test data available"
        )

    return row


def test_find_reorder_requirements_detects_low_stock(
    db_connection,
):
    (
        store_id,
        product_id,
        reorder_level,
        supplier_id,
    ) = get_reorder_candidate(db_connection)

    test_stock = reorder_level - 1

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE inventory
            SET stock_on_hand = %s
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                test_stock,
                store_id,
                product_id,
            ),
        )

    requirements = find_reorder_requirements(
        db_connection,
        TEST_ORDER_DATE,
    )

    matching_requirement = next(
        (
            requirement
            for requirement in requirements
            if requirement["store_id"] == store_id
            and requirement["product_id"] == product_id
        ),
        None,
    )

    assert matching_requirement is not None
    assert matching_requirement["supplier_id"] == supplier_id


def test_find_reorder_requirements_calculates_order_quantity(
    db_connection,
):
    (
        store_id,
        product_id,
        reorder_level,
        _,
    ) = get_reorder_candidate(db_connection)

    test_stock = reorder_level - 2

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE inventory
            SET stock_on_hand = %s
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                test_stock,
                store_id,
                product_id,
            ),
        )

    requirements = find_reorder_requirements(
        db_connection,
        TEST_ORDER_DATE,
    )

    matching_requirement = next(
        requirement
        for requirement in requirements
        if requirement["store_id"] == store_id
        and requirement["product_id"] == product_id
    )

    expected_quantity = (
        reorder_level * TARGET_STOCK_MULTIPLIER
        - test_stock
    )

    assert (
        matching_requirement["quantity"]
        == expected_quantity
    )


def test_group_reorder_requirements_groups_by_store_and_supplier():
    requirements = [
        {
            "store_id": 1,
            "supplier_id": 10,
            "product_id": 100,
            "quantity": 20,
        },
        {
            "store_id": 1,
            "supplier_id": 10,
            "product_id": 101,
            "quantity": 30,
        },
        {
            "store_id": 1,
            "supplier_id": 20,
            "product_id": 102,
            "quantity": 15,
        },
        {
            "store_id": 2,
            "supplier_id": 10,
            "product_id": 103,
            "quantity": 25,
        },
    ]

    grouped = group_reorder_requirements(
        requirements
    )

    assert len(grouped) == 3

    assert grouped[(1, 10)] == [
        {
            "product_id": 100,
            "quantity": 20,
        },
        {
            "product_id": 101,
            "quantity": 30,
        },
    ]

    assert grouped[(1, 20)] == [
        {
            "product_id": 102,
            "quantity": 15,
        }
    ]

    assert grouped[(2, 10)] == [
        {
            "product_id": 103,
            "quantity": 25,
        }
    ]


def test_create_purchase_orders_creates_orders(
    db_connection,
):
    (
        store_id,
        product_id,
        reorder_level,
        supplier_id,
    ) = get_reorder_candidate(db_connection)

    test_stock = reorder_level - 1

    with db_connection.cursor() as cursor:
        # Prevent unrelated inventory rows from triggering procurement.
        cursor.execute(
            """
            UPDATE inventory
            SET stock_on_hand = reorder_level + 1;
            """
        )

        # Force one known product below its reorder level.
        cursor.execute(
            """
            UPDATE inventory
            SET stock_on_hand = %s
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                test_stock,
                store_id,
                product_id,
            ),
        )

    rng = random.Random(42)

    purchase_order_ids = create_purchase_orders(
        db_connection,
        TEST_ORDER_DATE,
        rng,
    )

    assert len(purchase_order_ids) == 1

    purchase_order_id = purchase_order_ids[0]

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                supplier_id,
                store_id,
                order_date,
                expected_delivery_date,
                status
            FROM purchase_orders
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        order = cursor.fetchone()

        assert order is not None
        assert order[0] == supplier_id
        assert order[1] == store_id
        assert order[2] == TEST_ORDER_DATE
        assert order[3] > TEST_ORDER_DATE
        assert order[4] == "OPEN"

        cursor.execute(
            """
            SELECT
                product_id,
                quantity
            FROM purchase_order_items
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        item = cursor.fetchone()

    expected_quantity = (
        reorder_level * TARGET_STOCK_MULTIPLIER
        - test_stock
    )

    assert item is not None
    assert item[0] == product_id
    assert item[1] == expected_quantity

def test_existing_open_order_prevents_duplicate_reorder(
    db_connection,
):
    (
        store_id,
        product_id,
        reorder_level,
        supplier_id,
    ) = get_reorder_candidate(db_connection)

    test_stock = reorder_level - 1

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE inventory
            SET stock_on_hand = %s
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                test_stock,
                store_id,
                product_id,
            ),
        )

    rng = random.Random(42)

    first_order_ids = create_purchase_orders(
        db_connection,
        TEST_ORDER_DATE,
        rng,
    )

    assert first_order_ids

    requirements = find_reorder_requirements(
        db_connection,
        TEST_ORDER_DATE,
    )

    matching_requirement = next(
        (
            requirement
            for requirement in requirements
            if requirement["store_id"] == store_id
            and requirement["product_id"] == product_id
        ),
        None,
    )

    assert matching_requirement is None

def test_partial_receipt_reduces_stock_on_order(
    db_connection,
):
    (
        store_id,
        product_id,
        reorder_level,
        supplier_id,
    ) = get_reorder_candidate(db_connection)

    stock_on_hand = reorder_level - 1

    order_quantity = int(
        reorder_level * 5 - stock_on_hand
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE inventory
            SET stock_on_hand = %s
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                stock_on_hand,
                store_id,
                product_id,
            ),
        )

        cursor.execute(
            """
            SELECT create_purchase_order(
                %s,
                %s,
                %s,
                %s,
                %s
            );
            """,
            (
                supplier_id,
                store_id,
                TEST_ORDER_DATE,
                TEST_ORDER_DATE + timedelta(days=3),
                Jsonb(
                    [
                        {
                            "product_id": product_id,
                            "quantity": order_quantity,
                        }
                    ]
                ),
            ),
        )

        purchase_order_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT receive_goods(
                %s,
                %s,
                %s
            );
            """,
            (
                purchase_order_id,
                datetime(2021, 1, 6, 10, 0),
                Jsonb(
                    [
                        {
                            "line_number": 1,
                            "quantity": 10,
                        }
                    ]
                ),
            ),
        )

        cursor.fetchone()

    requirements = find_reorder_requirements(
        db_connection,
        TEST_ORDER_DATE,
    )

    matching_requirement = next(
        (
            requirement
            for requirement in requirements
            if requirement["store_id"] == store_id
            and requirement["product_id"] == product_id
        ),
        None,
    )

    assert matching_requirement is None
