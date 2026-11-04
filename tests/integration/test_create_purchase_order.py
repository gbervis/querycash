"""Integration tests for the PostgreSQL create_purchase_order() function.

These tests verify the core transactional behavior of purchase order creation,
including order creation, order items, supplier cost usage, total calculation,
input validation, supplier-product validation, and transaction rollback on
failure.

Tests run against the PostgreSQL database and are rolled back after each
test to preserve the initialized simulation state.
"""

import pytest

from psycopg.errors import RaiseException
from psycopg.types.json import Jsonb


def get_valid_purchase_order_data(conn):
    """Return valid store, supplier, product, and unit cost data."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                ps.supplier_id,
                i.store_id,
                ps.product_id,
                ps.unit_cost
            FROM product_suppliers AS ps
            JOIN inventory AS i
                ON i.product_id = ps.product_id
            JOIN suppliers AS s
                ON s.supplier_id = ps.supplier_id
            JOIN stores AS st
                ON st.store_id = i.store_id
            WHERE s.is_active = true
              AND st.is_active = true
              AND ps.valid_from <= TIMESTAMP '2021-01-04 00:00:00'
              AND (
                  ps.valid_to IS NULL
                  OR ps.valid_to > TIMESTAMP '2021-01-04 00:00:00'
              )
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

    if row is None:
        raise RuntimeError(
            "No valid purchase order test data available"
        )

    return row


def test_create_purchase_order_creates_order_and_items(
    db_connection,
):
    supplier_id, store_id, product_id, unit_cost = (
        get_valid_purchase_order_data(db_connection)
    )

    items = [
        {
            "product_id": product_id,
            "quantity": 10,
        }
    ]

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT create_purchase_order(
                %s,
                %s,
                DATE '2021-01-04',
                DATE '2021-01-07',
                %s
            );
            """,
            (
                supplier_id,
                store_id,
                Jsonb(items),
            ),
        )

        purchase_order_id = cursor.fetchone()[0]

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
        assert str(order[2]) == "2021-01-04"
        assert str(order[3]) == "2021-01-07"
        assert order[4] == "OPEN"

        cursor.execute(
            """
            SELECT
                product_id,
                quantity,
                unit_price
            FROM purchase_order_items
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        order_item = cursor.fetchone()

        assert order_item is not None
        assert order_item[0] == product_id
        assert float(order_item[1]) == 10
        assert float(order_item[2]) == float(unit_cost)


def test_create_purchase_order_calculates_total_amount(
    db_connection,
):
    supplier_id, store_id, product_id, unit_cost = (
        get_valid_purchase_order_data(db_connection)
    )

    items = [
        {
            "product_id": product_id,
            "quantity": 10,
        },
        {
            "product_id": product_id,
            "quantity": 3,
        },
    ]

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT create_purchase_order(
                %s,
                %s,
                DATE '2021-01-04',
                DATE '2021-01-07',
                %s
            );
            """,
            (
                supplier_id,
                store_id,
                Jsonb(items),
            ),
        )

        purchase_order_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT total_amount
            FROM purchase_orders
            WHERE purchase_order_id = %s;
            """,
            (purchase_order_id,),
        )

        total_amount = cursor.fetchone()[0]

    expected_total = round(
        (10 * float(unit_cost))
        + (3 * float(unit_cost)),
        2,
    )

    assert float(total_amount) == expected_total


def test_create_purchase_order_rejects_empty_items(
    db_connection,
):
    supplier_id, store_id, _, _ = (
        get_valid_purchase_order_data(db_connection)
    )

    with db_connection.cursor() as cursor:
        with pytest.raises(
            RaiseException,
            match=(
                "Purchase order must contain "
                "at least one item"
            ),
        ):
            cursor.execute(
                """
                SELECT create_purchase_order(
                    %s,
                    %s,
                    DATE '2021-01-04',
                    DATE '2021-01-07',
                    %s
                );
                """,
                (
                    supplier_id,
                    store_id,
                    Jsonb([]),
                ),
            )


def test_create_purchase_order_rejects_invalid_supplier_product(
    db_connection,
):
    supplier_id, store_id, _, _ = (
        get_valid_purchase_order_data(db_connection)
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT p.product_id
            FROM products AS p
            WHERE p.is_active = true
              AND NOT EXISTS (
                  SELECT 1
                  FROM product_suppliers AS ps
                  WHERE ps.product_id = p.product_id
                    AND ps.supplier_id = %s
                    AND ps.valid_from
                        <= TIMESTAMP '2021-01-04 00:00:00'
                    AND (
                        ps.valid_to IS NULL
                        OR ps.valid_to
                            > TIMESTAMP '2021-01-04 00:00:00'
                    )
              )
            LIMIT 1;
            """,
            (supplier_id,),
        )

        invalid_product_id = cursor.fetchone()[0]

        with pytest.raises(
            RaiseException,
            match="is not supplied by supplier",
        ):
            cursor.execute(
                """
                SELECT create_purchase_order(
                    %s,
                    %s,
                    DATE '2021-01-04',
                    DATE '2021-01-07',
                    %s
                );
                """,
                (
                    supplier_id,
                    store_id,
                    Jsonb(
                        [
                            {
                                "product_id": invalid_product_id,
                                "quantity": 10,
                            }
                        ]
                    ),
                ),
            )


def test_create_purchase_order_rolls_back_on_failure(
    db_connection,
):
    (
        supplier_id,
        store_id,
        valid_product_id,
        _,
    ) = get_valid_purchase_order_data(db_connection)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT p.product_id
            FROM products AS p
            WHERE p.is_active = true
              AND NOT EXISTS (
                  SELECT 1
                  FROM product_suppliers AS ps
                  WHERE ps.product_id = p.product_id
                    AND ps.supplier_id = %s
                    AND ps.valid_from
                        <= TIMESTAMP '2021-01-04 00:00:00'
                    AND (
                        ps.valid_to IS NULL
                        OR ps.valid_to
                            > TIMESTAMP '2021-01-04 00:00:00'
                    )
              )
            LIMIT 1;
            """,
            (supplier_id,),
        )

        invalid_product_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM purchase_orders;
            """
        )

        orders_before = cursor.fetchone()[0]

        cursor.execute(
            "SAVEPOINT before_failed_purchase_order;"
        )

        with pytest.raises(
            RaiseException,
            match="is not supplied by supplier",
        ):
            cursor.execute(
                """
                SELECT create_purchase_order(
                    %s,
                    %s,
                    DATE '2021-01-04',
                    DATE '2021-01-07',
                    %s
                );
                """,
                (
                    supplier_id,
                    store_id,
                    Jsonb(
                        [
                            {
                                "product_id": valid_product_id,
                                "quantity": 10,
                            },
                            {
                                "product_id": invalid_product_id,
                                "quantity": 10,
                            },
                        ]
                    ),
                ),
            )

        cursor.execute(
            "ROLLBACK TO SAVEPOINT "
            "before_failed_purchase_order;"
        )

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM purchase_orders;
            """
        )

        orders_after = cursor.fetchone()[0]

    assert orders_after == orders_before