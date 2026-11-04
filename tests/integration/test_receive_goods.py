"""Integration tests for the PostgreSQL receive_goods() function.

These tests verify the core transactional behavior of goods receipts,
including receipt creation, inventory updates, inventory movements,
partial receipts, purchase order completion, quantity validation,
and transaction rollback on failure.

Tests run against the PostgreSQL database and are rolled back after each
test to preserve the initialized simulation state.
"""

from datetime import datetime

import pytest

from psycopg.errors import RaiseException
from psycopg.types.json import Jsonb


TEST_ORDER_DATE = datetime(2021, 1, 4).date()
TEST_RECEIPT_DATETIME = datetime(2021, 1, 7, 10, 30)


def create_test_purchase_order(
    conn,
    quantity=20,
):
    """Create a valid purchase order and return its identifiers."""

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
              AND ps.valid_from
                  <= TIMESTAMP '2021-01-04 00:00:00'
              AND (
                  ps.valid_to IS NULL
                  OR ps.valid_to
                      > TIMESTAMP '2021-01-04 00:00:00'
              )
            ORDER BY
                i.store_id,
                ps.product_id
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        if row is None:
            raise RuntimeError(
                "No valid goods receipt test data available"
            )

        supplier_id, store_id, product_id = row

        items = [
            {
                "product_id": product_id,
                "quantity": quantity,
            }
        ]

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
                TEST_RECEIPT_DATETIME.date(),
                Jsonb(items),
            ),
        )

        purchase_order_id = cursor.fetchone()[0]

    return (
        purchase_order_id,
        store_id,
        product_id,
    )


def test_receive_goods_creates_receipt_and_item(
    db_connection,
):
    (
        purchase_order_id,
        _,
        product_id,
    ) = create_test_purchase_order(
        db_connection,
        quantity=20,
    )

    items = [
        {
            "line_number": 1,
            "quantity": 20,
        }
    ]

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
                TEST_RECEIPT_DATETIME,
                Jsonb(items),
            ),
        )

        goods_receipt_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT
                purchase_order_id,
                receipt_datetime
            FROM goods_receipts
            WHERE goods_receipt_id = %s;
            """,
            (goods_receipt_id,),
        )

        receipt = cursor.fetchone()

        assert receipt is not None
        assert receipt[0] == purchase_order_id
        assert receipt[1] == TEST_RECEIPT_DATETIME

        cursor.execute(
            """
            SELECT
                purchase_order_id,
                purchase_order_line_number,
                quantity
            FROM goods_receipt_items
            WHERE goods_receipt_id = %s;
            """,
            (goods_receipt_id,),
        )
        
        receipt_item = cursor.fetchone()

    assert receipt_item is not None
    assert receipt_item[0] == purchase_order_id
    assert receipt_item[1] == 1
    assert float(receipt_item[2]) == 20


def test_receive_goods_increases_inventory(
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
                TEST_RECEIPT_DATETIME,
                Jsonb(
                    [
                        {
                            "line_number": 1,
                            "quantity": 20,
                        }
                    ]
                ),
            ),
        )

        cursor.fetchone()

        cursor.execute(
            """
            SELECT
                stock_on_hand,
                last_restock_date
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (
                store_id,
                product_id,
            ),
        )

        stock_after, last_restock_date = (
            cursor.fetchone()
        )

    assert stock_after == stock_before + 20
    assert last_restock_date == TEST_RECEIPT_DATETIME


def test_receive_goods_creates_inventory_movement(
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
            SELECT receive_goods(
                %s,
                %s,
                %s
            );
            """,
            (
                purchase_order_id,
                TEST_RECEIPT_DATETIME,
                Jsonb(
                    [
                        {
                            "line_number": 1,
                            "quantity": 20,
                        }
                    ]
                ),
            ),
        )

        goods_receipt_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT
                im.store_id,
                im.product_id,
                im.movement_type,
                im.quantity,
                mgr.goods_receipt_id
            FROM inventory_movements AS im
            JOIN movement_goods_receipts AS mgr
                ON mgr.movement_id = im.movement_id
            WHERE mgr.goods_receipt_id = %s;
            """,
            (goods_receipt_id,),
        )

        movement = cursor.fetchone()

    assert movement is not None
    assert movement[0] == store_id
    assert movement[1] == product_id
    assert movement[2] == "RECEIPT"
    assert float(movement[3]) == 20
    assert movement[4] == goods_receipt_id


def test_partial_receipt_keeps_purchase_order_open(
    db_connection,
):
    (
        purchase_order_id,
        _,
        _,
    ) = create_test_purchase_order(
        db_connection,
        quantity=20,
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
                TEST_RECEIPT_DATETIME,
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

        cursor.execute(
            """
            SELECT status
            FROM purchase_orders
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        status_after_partial = cursor.fetchone()[0]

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
                TEST_RECEIPT_DATETIME,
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

        cursor.execute(
            """
            SELECT status
            FROM purchase_orders
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        status_after_complete = cursor.fetchone()[0]

    assert status_after_partial == "OPEN"
    assert status_after_complete == "RECEIVED"


def test_receive_goods_rejects_quantity_above_remaining(
    db_connection,
):
    (
        purchase_order_id,
        _,
        _,
    ) = create_test_purchase_order(
        db_connection,
        quantity=20,
    )

    with db_connection.cursor() as cursor:
        with pytest.raises(
            RaiseException,
            match=(
                "Received quantity exceeds "
                "remaining quantity"
            ),
        ):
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
                    TEST_RECEIPT_DATETIME,
                    Jsonb(
                        [
                            {
                                "line_number": 1,
                                "quantity": 21,
                            }
                        ]
                    ),
                ),
            )


def test_receive_goods_rolls_back_on_failure(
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

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM goods_receipts
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        receipts_before = cursor.fetchone()[0]

        cursor.execute(
            "SAVEPOINT before_failed_receipt;"
        )

        with pytest.raises(
            RaiseException,
            match="does not exist in purchase order",
        ):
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
                    TEST_RECEIPT_DATETIME,
                    Jsonb(
                        [
                            {
                                "line_number": 1,
                                "quantity": 10,
                            },
                            {
                                "line_number": 999999,
                                "quantity": 5,
                            },
                        ]
                    ),
                ),
            )

        cursor.execute(
            """
            ROLLBACK TO SAVEPOINT
            before_failed_receipt;
            """
        )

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

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM goods_receipts
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        receipts_after = cursor.fetchone()[0]

    assert stock_after == stock_before
    assert receipts_after == receipts_before
