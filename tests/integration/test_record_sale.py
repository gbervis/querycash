import pytest

from synthetic_database.db import get_connection


@pytest.fixture
def db_connection():
    """Provide a database connection and roll back changes after each test."""
    conn = get_connection("test_runner")

    try:
        yield conn
    finally:
        # Keep integration tests isolated from the persistent database state.
        conn.rollback()
        conn.close()


def test_record_sale_creates_sale(db_connection):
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

        store_id, employee_id, product_id = cursor.fetchone()

        cursor.execute(
            """
            SELECT record_sale(
                %s,
                NULL,
                %s,
                TIMESTAMP '2021-01-03 12:00:00',
                'CARD',
                %s::jsonb
            );
            """,
            (
                store_id,
                employee_id,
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