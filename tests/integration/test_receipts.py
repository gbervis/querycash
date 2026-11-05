"""Integration tests for synthetic goods receipt simulation."""

from datetime import date, datetime, timedelta

from psycopg.types.json import Jsonb

from synthetic_database.simulation.receipts import (
    find_due_purchase_orders,
    receive_due_purchase_orders,
)


TEST_ORDER_DATE = date(2021, 1, 4)
TEST_DELIVERY_DATE = date(2021, 1, 7)


def create_test_purchase_order(
    conn,
    quantity=20,
):
    """Create a valid purchase order for receipt simulation tests."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                ps.supplier_id,
                i.store_id,
                ps.product_id
            FROM product_suppliers AS ps
            JOIN inventory AS i
                ON i.product_id = ps.product_id
            JOIN suppliers AS s
                ON s.supplier_id = ps.supplier_id
            JOIN stores AS st
                ON st.store_id = i.store_id
            WHERE s.is_active = true
              AND st.is_active = true
              AND ps.valid_from <= %s
              AND (
                  ps.valid_to IS NULL
                  OR ps.valid_to > %s
              )
            ORDER BY
                i.store_id,
                ps.product_id
            LIMIT 1;
            """,
            (
                TEST_ORDER_DATE,
                TEST_ORDER_DATE,
            ),
        )

        supplier_id, store_id, product_id = (
            cursor.fetchone()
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
                TEST_DELIVERY_DATE,
                Jsonb(
                    [
                        {
                            "product_id": product_id,
                            "quantity": quantity,
                        }
                    ]
                ),
            ),
        )

        purchase_order_id = cursor.fetchone()[0]

    return (
        purchase_order_id,
        store_id,
        product_id,
    )


def test_find_due_purchase_orders_excludes_future_orders(
    db_connection,
):
    purchase_order_id, _, _ = (
        create_test_purchase_order(
            db_connection,
            quantity=20,
        )
    )

    due_orders = find_due_purchase_orders(
        db_connection,
        TEST_DELIVERY_DATE - timedelta(days=1),
    )

    due_order_ids = {
        order["purchase_order_id"]
        for order in due_orders
    }

    assert purchase_order_id not in due_order_ids


def test_find_due_purchase_orders_includes_due_orders(
    db_connection,
):
    purchase_order_id, _, _ = (
        create_test_purchase_order(
            db_connection,
            quantity=20,
        )
    )

    due_orders = find_due_purchase_orders(
        db_connection,
        TEST_DELIVERY_DATE,
    )

    purchase_order = next(
        order
        for order in due_orders
        if order["purchase_order_id"]
        == purchase_order_id
    )

    assert purchase_order["items"] == [
        {
            "line_number": 1,
            "quantity": 20,
        }
    ]


def test_receive_due_purchase_orders_updates_inventory(
    db_connection,
):
    (
        purchase_order_id,
        store_id,
        product_id,
    ) = create_test_purchase_order(
        db_connection,
        quantity=20,
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                store_id,
                product_id,
            ),
        )

        stock_before = cursor.fetchone()[0]

    receipt_ids = receive_due_purchase_orders(
        db_connection,
        TEST_DELIVERY_DATE,
    )

    assert receipt_ids

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                status
            FROM purchase_orders
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        status = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                store_id,
                product_id,
            ),
        )

        stock_after = cursor.fetchone()[0]

    assert status == "RECEIVED"
    assert stock_after == stock_before + 20


def test_partial_receipt_only_receives_remaining_quantity(
    db_connection,
):
    (
        purchase_order_id,
        store_id,
        product_id,
    ) = create_test_purchase_order(
        db_connection,
        quantity=20,
    )

    partial_receipt_datetime = datetime(
        2021,
        1,
        6,
        10,
        0,
    )

    with db_connection.cursor() as cursor:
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
                partial_receipt_datetime,
                Jsonb(
                    [
                        {
                            "line_number": 1,
                            "quantity": 8,
                        }
                    ]
                ),
            ),
        )

        cursor.fetchone()

        cursor.execute(
            """
            SELECT stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                store_id,
                product_id,
            ),
        )

        stock_after_partial = cursor.fetchone()[0]

    due_orders = find_due_purchase_orders(
        db_connection,
        TEST_DELIVERY_DATE,
    )

    purchase_order = next(
        order
        for order in due_orders
        if order["purchase_order_id"]
        == purchase_order_id
    )

    assert purchase_order["items"] == [
        {
            "line_number": 1,
            "quantity": 12,
        }
    ]

    receive_due_purchase_orders(
        db_connection,
        TEST_DELIVERY_DATE,
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                store_id,
                product_id,
            ),
        )

        stock_after_complete = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT status
            FROM purchase_orders
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        status = cursor.fetchone()[0]

    assert (
        stock_after_complete
        == stock_after_partial + 12
    )
    assert status == "RECEIVED"
