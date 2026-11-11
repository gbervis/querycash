from datetime import datetime, timedelta
from decimal import Decimal

import pytest


def get_active_product_price(
    conn,
):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                product_price_id,
                product_id,
                price,
                valid_from
            FROM product_prices
            WHERE valid_to IS NULL
            ORDER BY product_id
            LIMIT 1
            """
        )

        return cur.fetchone()


def test_change_product_price_creates_new_version(
    db_connection,
):
    (
        old_price_id,
        product_id,
        old_price,
        old_valid_from,
    ) = get_active_product_price(db_connection)

    new_price = old_price + Decimal("1.00")

    effective_datetime = datetime(
        2021, 2, 1, 7, 0
    )

    with db_connection.cursor() as cur:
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

        cur.execute(
            """
            SELECT
                valid_to,
                updated_at,
                updated_by
            FROM product_prices
            WHERE product_price_id = %s
            """,
            (old_price_id,),
        )

        (
            old_valid_to,
            old_updated_at,
            old_updated_by,
        ) = cur.fetchone()

        cur.execute(
            """
            SELECT
                price,
                valid_from,
                valid_to,
                created_at,
                created_by
            FROM product_prices
            WHERE product_id = %s
              AND valid_to IS NULL
            """,
            (product_id,),
        )

        (
            current_price,
            current_valid_from,
            current_valid_to,
            current_created_at,
            current_created_by,
        ) = cur.fetchone()

    assert old_valid_to == effective_datetime
    assert old_updated_at == effective_datetime
    assert old_updated_by == "test_runner"

    assert current_price == new_price
    assert current_valid_from == effective_datetime
    assert current_valid_to is None
    assert current_created_at == effective_datetime
    assert current_created_by == "test_runner"


def test_change_product_price_rejects_zero_price(
    db_connection,
):
    (
        _,
        product_id,
        _,
        _,
    ) = get_active_product_price(db_connection)

    with pytest.raises(
        Exception,
        match="Product price must be greater than zero",
    ):
        with db_connection.cursor() as cur:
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
                    Decimal("0.00"),
                    datetime(2021, 2, 1, 7, 0),
                ),
            )


def test_change_product_price_rejects_negative_price(
    db_connection,
):
    (
        _,
        product_id,
        _,
        _,
    ) = get_active_product_price(db_connection)

    with pytest.raises(
        Exception,
        match="Product price must be greater than zero",
    ):
        with db_connection.cursor() as cur:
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
                    Decimal("-1.00"),
                    datetime(2021, 2, 1, 7, 0),
                ),
            )


def test_change_product_price_rejects_invalid_date(
    db_connection,
):
    (
        _,
        product_id,
        old_price,
        old_valid_from,
    ) = get_active_product_price(db_connection)

    with pytest.raises(
        Exception,
        match=(
            "New product price must become effective "
            "after the current version"
        ),
    ):
        with db_connection.cursor() as cur:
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
                    old_price + Decimal("1.00"),
                    old_valid_from,
                ),
            )

def test_sales_use_price_valid_at_sale_datetime(
    db_connection,
    next_simulation_month,
):
    old_sale_datetime = (
        next_simulation_month
        - timedelta(days=1)
        + timedelta(hours=12)
    )
    
    effective_datetime = (
        next_simulation_month
        + timedelta(hours=7)
    )
    
    new_sale_datetime = (
        next_simulation_month
        + timedelta(hours=12)
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id,
                pp.price
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            JOIN product_prices AS pp
                ON pp.product_id = i.product_id
            WHERE e.is_active = true
              AND pp.valid_from <= %s
              AND (
                  pp.valid_to IS NULL
                  OR pp.valid_to > %s
              )
            ORDER BY i.store_id, i.product_id
            LIMIT 1
            """,
            (
                old_sale_datetime,
                old_sale_datetime,
            ),
        )

        row = cur.fetchone()

        assert row is not None

        (
            store_id,
            employee_id,
            product_id,
            old_price,
        ) = row

        new_price = old_price + Decimal("1.00")

        cur.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                %s,
                'CARD',
                %s::jsonb
            )
            """,
            (
                store_id,
                employee_id,
                old_sale_datetime,
                (
                    f'[{{"product_id": {product_id}, '
                    f'"quantity": 1}}]'
                ),
            ),
        )

        old_sale_id = cur.fetchone()[0]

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

        cur.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                %s,
                'CARD',
                %s::jsonb
            )
            """,
            (
                store_id,
                employee_id,
                new_sale_datetime,
                (
                    f'[{{"product_id": {product_id}, '
                    f'"quantity": 1}}]'
                ),
            ),
        )

        new_sale_id = cur.fetchone()[0]

        cur.execute(
            """
            SELECT unit_price
            FROM sale_items
            WHERE sale_id = %s
              AND product_id = %s
            """,
            (
                old_sale_id,
                product_id,
            ),
        )

        old_sale_price = cur.fetchone()[0]

        cur.execute(
            """
            SELECT unit_price
            FROM sale_items
            WHERE sale_id = %s
              AND product_id = %s
            """,
            (
                new_sale_id,
                product_id,
            ),
        )

        new_sale_price = cur.fetchone()[0]

    assert old_sale_price == old_price
    assert new_sale_price == new_price
