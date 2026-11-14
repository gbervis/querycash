"""Integration tests for the PostgreSQL record_sale() function.

These tests verify the core transactional behavior of a sale, including
sale creation, sale items, inventory updates, inventory movements, totals,
input validation, and transaction rollback on failure.

Tests run against the PostgreSQL database and are rolled back after each
test to preserve the initialized simulation state.
"""

from datetime import timedelta

import psycopg
import pytest


def test_record_sale_creates_sale(
    db_connection,
    simulation_end_datetime,
):
    """Verify that record_sale() creates a valid sale record."""
    with db_connection.cursor() as cursor:
        # Select existing related data instead of relying on hard-coded IDs.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            WHERE e.is_active = true
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id, product_id = row

        cursor.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                %s,
                'CARD',
                %s::jsonb
            );
            """,
            (
                store_id,
                employee_id,
                simulation_end_datetime,
                f'[{{"product_id": {product_id}, "quantity": 1}}]',
            ),
        )

        sale_id = cursor.fetchone()[0]

        # Verify the sale header created by the database function.
        cursor.execute(
            """
            SELECT
                store_id,
                employee_id,
                total_amount
            FROM sales
            WHERE sale_id = %s;
            """,
            (sale_id,),
        )

        sale = cursor.fetchone()

        assert sale is not None
        assert sale[0] == store_id
        assert sale[1] == employee_id
        assert sale[2] > 0


def test_record_sale_decreases_inventory(
    db_connection,
    simulation_end_datetime,
):
    """Verify that record_sale() decreases inventory by the quantity sold."""
    with db_connection.cursor() as cursor:
        # Select a valid store, employee, and stocked product.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id,
                i.stock_on_hand
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            WHERE e.is_active = true
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id, product_id, stock_before = row
        quantity_sold = 2

        cursor.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                %s,
                'CARD',
                %s::jsonb
            );
            """,
            (
                store_id,
                employee_id,
                simulation_end_datetime,
                (
                    f'[{{"product_id": {product_id}, '
                    f'"quantity": {quantity_sold}}}]'
                ),
            ),
        )

        # Verify the inventory state after the sale.
        cursor.execute(
            """
            SELECT stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (store_id, product_id),
        )

        stock_after = cursor.fetchone()[0]

        assert stock_after == stock_before - quantity_sold


def test_record_sale_creates_inventory_movement(
    db_connection,
    simulation_end_datetime,
):
    """Verify that a sale creates the corresponding inventory movement."""
    with db_connection.cursor() as cursor:
        # Select a valid store, employee, and stocked product.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            WHERE e.is_active = true
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id, product_id = row
        quantity_sold = 2

        cursor.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                %s,
                'CARD',
                %s::jsonb
            );
            """,
            (
                store_id,
                employee_id,
                simulation_end_datetime,
                (
                    f'[{{"product_id": {product_id}, '
                    f'"quantity": {quantity_sold}}}]'
                ),
            ),
        )

        sale_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT
                im.movement_type,
                im.quantity,
                im.store_id,
                im.product_id
            FROM inventory_movements AS im
            JOIN movement_sales AS ms
                ON ms.movement_id = im.movement_id
            WHERE ms.sale_id = %s;
            """,
            (sale_id,),
        )

        movement = cursor.fetchone()

        assert movement is not None

        movement_type, quantity, movement_store_id, movement_product_id = (
            movement
        )

        assert movement_type == "SALE"
        assert quantity == -quantity_sold
        assert movement_store_id == store_id
        assert movement_product_id == product_id


def test_record_sale_creates_multiple_sale_items(
    db_connection,
    simulation_end_datetime,
):
    """Verify that record_sale() creates one sale item per product sold."""
    with db_connection.cursor() as cursor:
        # Select two different products stocked by the same store.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            WHERE e.is_active = true
              AND i.store_id = (
                  SELECT store_id
                  FROM inventory
                  GROUP BY store_id
                  HAVING COUNT(*) >= 2
                  ORDER BY store_id
                  LIMIT 1
              )
            ORDER BY i.product_id
            LIMIT 2;
            """
        )

        rows = cursor.fetchall()

        assert len(rows) == 2

        store_id = rows[0][0]
        employee_id = rows[0][1]
        product_id_1 = rows[0][2]
        product_id_2 = rows[1][2]

        cursor.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                %s,
                'CARD',
                %s::jsonb
            );
            """,
            (
                store_id,
                employee_id,
                simulation_end_datetime,
                (
                    f'[{{"product_id": {product_id_1}, "quantity": 2}}, '
                    f'{{"product_id": {product_id_2}, "quantity": 1}}]'
                ),
            ),
        )

        sale_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT
                line_number,
                product_id,
                quantity
            FROM sale_items
            WHERE sale_id = %s
            ORDER BY line_number;
            """,
            (sale_id,),
        )

        sale_items = cursor.fetchall()

        assert len(sale_items) == 2

        assert sale_items[0][0] == 1
        assert sale_items[0][1] == product_id_1
        assert sale_items[0][2] == 2

        assert sale_items[1][0] == 2
        assert sale_items[1][1] == product_id_2
        assert sale_items[1][2] == 1


def test_record_sale_calculates_total_amount(
    db_connection,
    simulation_end_datetime,
):
    """Verify that the sale total equals the sum of its sale items."""
    with db_connection.cursor() as cursor:
        # Select two products stocked by the same store.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            WHERE e.is_active = true
              AND i.store_id = (
                  SELECT store_id
                  FROM inventory
                  GROUP BY store_id
                  HAVING COUNT(*) >= 2
                  ORDER BY store_id
                  LIMIT 1
              )
            ORDER BY i.product_id
            LIMIT 2;
            """
        )

        rows = cursor.fetchall()

        assert len(rows) == 2

        store_id = rows[0][0]
        employee_id = rows[0][1]
        product_id_1 = rows[0][2]
        product_id_2 = rows[1][2]

        cursor.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                %s,
                'CARD',
                %s::jsonb
            );
            """,
            (
                store_id,
                employee_id,
                simulation_end_datetime,
                (
                    f'[{{"product_id": {product_id_1}, "quantity": 2}}, '
                    f'{{"product_id": {product_id_2}, "quantity": 3}}]'
                ),
            ),
        )

        sale_id = cursor.fetchone()[0]

        # Calculate the expected total from the persisted sale items.
        cursor.execute(
            """
            SELECT SUM(ROUND(quantity * unit_price, 2))
            FROM sale_items
            WHERE sale_id = %s;
            """,
            (sale_id,),
        )

        expected_total = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT total_amount
            FROM sales
            WHERE sale_id = %s;
            """,
            (sale_id,),
        )

        actual_total = cursor.fetchone()[0]

        assert actual_total == expected_total


def test_record_sale_rejects_empty_items(
    db_connection,
    simulation_end_datetime,
):
    """Verify that record_sale() rejects a sale without items."""
    with db_connection.cursor() as cursor:
        # Select a valid store and employee so that only the item list is invalid.
        cursor.execute(
            """
            SELECT
                s.store_id,
                e.employee_id
            FROM stores AS s
            JOIN employees AS e
                ON e.store_id = s.store_id
            WHERE s.is_active = true
              AND e.is_active = true
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id = row

        with pytest.raises(
            psycopg.errors.RaiseException,
            match="Sale must contain at least one item",
        ):
            cursor.execute(
                """
                SELECT record_sale(
                    %s,
                    NULL,
                    %s,
                    %s,
                    'CARD',
                    '[]'::jsonb
                );
                """,
                (
                    store_id,
                    employee_id,
                    simulation_end_datetime,
                ),
            )


@pytest.mark.parametrize("invalid_quantity", [0, -1])
def test_record_sale_rejects_invalid_quantity(
    db_connection,
    invalid_quantity,
    simulation_end_datetime,
):
    """Verify that record_sale() rejects zero and negative quantities."""
    with db_connection.cursor() as cursor:
        # Select a valid store, employee, and stocked product.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            WHERE e.is_active = true
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id, product_id = row

        with pytest.raises(
            psycopg.errors.RaiseException,
            match=f"Invalid quantity for product {product_id}",
        ):
            cursor.execute(
                """
                SELECT record_sale(
                    %s,
                    NULL,
                    %s,
                    %s,
                    'CARD',
                    %s::jsonb
                );
                """,
                (
                    store_id,
                    employee_id,
                    simulation_end_datetime,
                    (
                        f'[{{"product_id": {product_id}, '
                        f'"quantity": {invalid_quantity}}}]'
                    ),
                ),
            )


def test_record_sale_rejects_unstocked_product(
    db_connection,
    simulation_end_datetime,
):
    """Verify that a sale rejects a product not stocked by the store."""
    with db_connection.cursor() as cursor:
        # Select a valid store and employee.
        cursor.execute(
            """
            SELECT
                s.store_id,
                e.employee_id
            FROM stores AS s
            JOIN employees AS e
                ON e.store_id = s.store_id
            WHERE s.is_active = true
              AND e.is_active = true
            ORDER BY s.store_id
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id = row

        # Select a product with a valid price at the configured simulation end
        # that is not stocked by this store.
        cursor.execute(
            """
            SELECT p.product_id
            FROM products AS p
            WHERE p.is_active = true
              AND EXISTS (
                  SELECT 1
                  FROM product_prices AS pp
                  WHERE pp.product_id = p.product_id
                    AND pp.valid_from <= %s
                    AND (
                        pp.valid_to IS NULL
                        OR pp.valid_to > %s
                    )
              )
              AND NOT EXISTS (
                  SELECT 1
                  FROM inventory AS i
                  WHERE i.store_id = %s
                    AND i.product_id = p.product_id
              )
            ORDER BY p.product_id
            LIMIT 1;
            """,
            (
                simulation_end_datetime,
                simulation_end_datetime,
                store_id,
            ),
        )

        row = cursor.fetchone()

        assert row is not None

        product_id = row[0]

        with pytest.raises(
            psycopg.errors.RaiseException,
            match=(
                f"Product {product_id} is not stocked "
                f"at store {store_id}"
            ),
        ):
            cursor.execute(
                """
                SELECT record_sale(
                    %s,
                    NULL,
                    %s,
                    %s,
                    'CARD',
                    %s::jsonb
                );
                """,
                (
                    store_id,
                    employee_id,
                    simulation_end_datetime,
                    (
                        f'[{{"product_id": {product_id}, '
                        f'"quantity": 1}}]'
                    ),
                ),
            )


def test_record_sale_rolls_back_on_failure(
    db_connection,
    simulation_end_datetime,
):
    """Verify that a failed sale does not leave partial changes."""
    with db_connection.cursor() as cursor:
        # Select a valid store, employee, and stocked product.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id,
                i.stock_on_hand
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            WHERE e.is_active = true
            ORDER BY i.store_id, i.product_id
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        (
            store_id,
            employee_id,
            stocked_product_id,
            stock_before,
        ) = row

        # Select a valid product that is not stocked by this store.
        cursor.execute(
            """
            SELECT p.product_id
            FROM products AS p
            WHERE p.is_active = true
              AND EXISTS (
                  SELECT 1
                  FROM product_prices AS pp
                  WHERE pp.product_id = p.product_id
                    AND pp.valid_from <= %s
                    AND (
                        pp.valid_to IS NULL
                        OR pp.valid_to > %s
                    )
              )
              AND NOT EXISTS (
                  SELECT 1
                  FROM inventory AS i
                  WHERE i.store_id = %s
                    AND i.product_id = p.product_id
              )
            ORDER BY p.product_id
            LIMIT 1;
            """,
            (
                simulation_end_datetime,
                simulation_end_datetime,
                store_id,
            ),
        )

        row = cursor.fetchone()

        assert row is not None

        unstocked_product_id = row[0]

        # Record the current number of sales.
        cursor.execute("SELECT COUNT(*) FROM sales;")
        sales_before = cursor.fetchone()[0]

        # A savepoint allows us to recover from the expected PostgreSQL error
        # and inspect the database state afterwards.
        cursor.execute("SAVEPOINT before_failed_sale;")

        with pytest.raises(
            psycopg.errors.RaiseException,
            match=(
                f"Product {unstocked_product_id} is not stocked "
                f"at store {store_id}"
            ),
        ):
            cursor.execute(
                """
                SELECT record_sale(
                    %s,
                    NULL,
                    %s,
                    %s,
                    'CARD',
                    %s::jsonb
                );
                """,
                (
                    store_id,
                    employee_id,
                    simulation_end_datetime,
                    (
                        f'[{{"product_id": {stocked_product_id}, '
                        f'"quantity": 2}}, '
                        f'{{"product_id": {unstocked_product_id}, '
                        f'"quantity": 1}}]'
                    ),
                ),
            )

        # Recover the transaction after the expected exception.
        cursor.execute("ROLLBACK TO SAVEPOINT before_failed_sale;")

        # The first product's stock must be unchanged.
        cursor.execute(
            """
            SELECT stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (store_id, stocked_product_id),
        )

        stock_after = cursor.fetchone()[0]

        # The failed sale itself must not exist either.
        cursor.execute("SELECT COUNT(*) FROM sales;")
        sales_after = cursor.fetchone()[0]

        assert stock_after == stock_before
        assert sales_after == sales_before


def test_record_sale_rejects_product_without_valid_price(db_connection):
    """Verify that a sale rejects a product without a valid price."""
    with db_connection.cursor() as cursor:
        # Select a stocked product and its earliest price date.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id,
                MIN(pp.valid_from)
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            JOIN product_prices AS pp
                ON pp.product_id = i.product_id
            WHERE e.is_active = true
            GROUP BY
                i.store_id,
                e.employee_id,
                i.product_id
            ORDER BY i.store_id, i.product_id
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        (
            store_id,
            employee_id,
            product_id,
            first_price_date,
        ) = row

        # Deliberately use a timestamp before the product's first price.
        sale_datetime = first_price_date - timedelta(seconds=1)

        with pytest.raises(
            psycopg.errors.RaiseException,
            match=f"No valid price found for product {product_id}",
        ):
            cursor.execute(
                """
                SELECT record_sale(
                    %s,
                    NULL,
                    %s,
                    %s,
                    'CARD',
                    %s::jsonb
                );
                """,
                (
                    store_id,
                    employee_id,
                    sale_datetime,
                    (
                        f'[{{"product_id": {product_id}, '
                        f'"quantity": 1}}]'
                    ),
                ),
            )


def test_record_sale_rejects_inactive_store(
    db_connection,
    simulation_end_datetime,
):
    """Verify that record_sale() rejects sales from an inactive store."""
    with db_connection.cursor() as cursor:
        # Select a valid store, employee, and stocked product.
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            JOIN stores AS s
                ON s.store_id = i.store_id
            WHERE s.is_active = true
              AND e.is_active = true
            ORDER BY i.store_id, i.product_id
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id, product_id = row

        # Make the store inactive for this test only.
        cursor.execute(
            """
            UPDATE stores
            SET is_active = false
            WHERE store_id = %s;
            """,
            (store_id,),
        )

        with pytest.raises(
            psycopg.errors.RaiseException,
            match=(
                f"Store {store_id} does not exist or is inactive"
            ),
        ):
            cursor.execute(
                """
                SELECT record_sale(
                    %s,
                    NULL,
                    %s,
                    %s,
                    'CARD',
                    %s::jsonb
                );
                """,
                (
                    store_id,
                    employee_id,
                    simulation_end_datetime,
                    (
                        f'[{{"product_id": {product_id}, '
                        f'"quantity": 1}}]'
                    ),
                ),
            )


def test_record_sale_rejects_inactive_employee(
    db_connection,
    simulation_end_datetime,
):
    """Verify that record_sale() rejects sales by an inactive employee."""
    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                i.store_id,
                e.employee_id,
                i.product_id
            FROM inventory AS i
            JOIN employees AS e
                ON e.store_id = i.store_id
            JOIN stores AS s
                ON s.store_id = i.store_id
            WHERE s.is_active = true
              AND e.is_active = true
            ORDER BY i.store_id, i.product_id
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

        assert row is not None

        store_id, employee_id, product_id = row

        cursor.execute(
            """
            UPDATE employees
            SET is_active = false
            WHERE employee_id = %s;
            """,
            (employee_id,),
        )

        with pytest.raises(
            psycopg.errors.RaiseException,
            match=(
                f"Employee {employee_id} does not exist, "
                f"is inactive, or is not assigned to store {store_id}"
            ),
        ):
            cursor.execute(
                """
                SELECT record_sale(
                    %s,
                    NULL,
                    %s,
                    %s,
                    'CARD',
                    %s::jsonb
                );
                """,
                (
                    store_id,
                    employee_id,
                    simulation_end_datetime,
                    (
                        f'[{{"product_id": {product_id}, '
                        f'"quantity": 1}}]'
                    ),
                ),
            )
