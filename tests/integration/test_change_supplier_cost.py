from datetime import datetime, timedelta
from decimal import Decimal

import psycopg
import pytest


def get_active_product_supplier(
    conn: psycopg.Connection,
) -> tuple[int, int, Decimal, datetime]:
    """Return one active product-supplier relationship."""

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                product_id,
                supplier_id,
                unit_cost,
                valid_from
            FROM product_suppliers
            WHERE valid_to IS NULL
            ORDER BY product_id
            LIMIT 1
            """
        )

        row = cur.fetchone()

    assert row is not None

    return row


def test_change_supplier_cost_creates_new_version(
    db_connection,
    next_simulation_month,
):
    product_id, supplier_id, old_cost, valid_from = (
        get_active_product_supplier(db_connection)
    )

    effective_datetime = (
        next_simulation_month
        + timedelta(hours=12)
    )
    new_cost = old_cost + Decimal("1.00")

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT change_supplier_cost(
                %s, %s, %s, %s
            )
            """,
            (
                product_id,
                supplier_id,
                new_cost,
                effective_datetime,
            ),
        )

        cur.execute(
            """
            SELECT
                unit_cost,
                valid_from,
                valid_to
            FROM product_suppliers
            WHERE product_id = %s
              AND supplier_id = %s
            ORDER BY valid_from
            """,
            (product_id, supplier_id),
        )

        rows = cur.fetchall()

    old_version = next(
        row
        for row in rows
        if row[1] == valid_from
    )

    new_version = next(
        row
        for row in rows
        if row[1] == effective_datetime
    )

    assert old_version[0] == old_cost
    assert old_version[2] == effective_datetime

    assert new_version[0] == new_cost
    assert new_version[1] == effective_datetime
    assert new_version[2] is None


def test_change_supplier_cost_rejects_zero_cost(
    db_connection,
):
    product_id, supplier_id, _, _ = (
        get_active_product_supplier(db_connection)
    )

    with pytest.raises(
        psycopg.errors.RaiseException,
        match="Supplier unit cost must be greater than zero",
    ):
        with db_connection.cursor() as cur:
            cur.execute(
                """
                SELECT change_supplier_cost(
                    %s, %s, %s, %s
                )
                """,
                (
                    product_id,
                    supplier_id,
                    Decimal("0.00"),
                    datetime(2021, 1, 10, 12, 0),
                ),
            )


def test_change_supplier_cost_rejects_negative_cost(
    db_connection,
):
    product_id, supplier_id, _, _ = (
        get_active_product_supplier(db_connection)
    )

    with pytest.raises(
        psycopg.errors.RaiseException,
        match="Supplier unit cost must be greater than zero",
    ):
        with db_connection.cursor() as cur:
            cur.execute(
                """
                SELECT change_supplier_cost(
                    %s, %s, %s, %s
                )
                """,
                (
                    product_id,
                    supplier_id,
                    Decimal("-1.00"),
                    datetime(2021, 1, 10, 12, 0),
                ),
            )


def test_change_supplier_cost_rejects_invalid_date(
    db_connection,
):
    product_id, supplier_id, old_cost, valid_from = (
        get_active_product_supplier(db_connection)
    )

    with pytest.raises(
        psycopg.errors.RaiseException,
        match="New supplier cost must become effective after the current version",
    ):
        with db_connection.cursor() as cur:
            cur.execute(
                """
                SELECT change_supplier_cost(
                    %s, %s, %s, %s
                )
                """,
                (
                    product_id,
                    supplier_id,
                    old_cost + Decimal("1.00"),
                    valid_from,
                ),
            )


def test_purchase_orders_use_historical_supplier_cost(
    db_connection,
    next_simulation_month,
):
    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                ps.product_id,
                ps.supplier_id,
                ps.unit_cost,
                i.store_id
            FROM product_suppliers AS ps
            JOIN inventory AS i
                ON i.product_id = ps.product_id
            WHERE ps.valid_to IS NULL
            ORDER BY ps.product_id, i.store_id
            LIMIT 1
            """
        )
    
        row = cur.fetchone()
    
    assert row is not None
    
    product_id, supplier_id, old_cost, store_id = row

    new_cost = old_cost + Decimal("1.00")

    first_order_date = next_simulation_month
    cost_change_date = next_simulation_month + timedelta(days=1)
    second_order_date = next_simulation_month + timedelta(days=2)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT create_purchase_order(
                %s,
                %s,
                %s,
                %s,
                %s::jsonb
            )
            """,
            (
                supplier_id,
                store_id,
                first_order_date.date(),
                first_order_date.date(),
                f"""[
                    {{
                        "product_id": {product_id},
                        "quantity": 1
                    }}
                ]""",
            ),
        )

        first_order_id = cur.fetchone()[0]

        cur.execute(
            """
            SELECT change_supplier_cost(
                %s, %s, %s, %s
            )
            """,
            (
                product_id,
                supplier_id,
                new_cost,
                cost_change_date,
            ),
        )

        cur.execute(
            """
            SELECT create_purchase_order(
                %s,
                %s,
                %s,
                %s,
                %s::jsonb
            )
            """,
            (
                supplier_id,
                store_id,
                second_order_date.date(),
                second_order_date.date(),
                f"""[
                    {{
                        "product_id": {product_id},
                        "quantity": 1
                    }}
                ]""",
            ),
        )

        second_order_id = cur.fetchone()[0]

        cur.execute(
            """
            SELECT unit_price
            FROM purchase_order_items
            WHERE purchase_order_id = %s
              AND line_number = 1
            """,
            (first_order_id,),
        )

        first_order_cost = cur.fetchone()[0]

        cur.execute(
            """
            SELECT unit_price
            FROM purchase_order_items
            WHERE purchase_order_id = %s
              AND line_number = 1
            """,
            (second_order_id,),
        )

        second_order_cost = cur.fetchone()[0]

    assert first_order_cost == old_cost
    assert second_order_cost == new_cost
