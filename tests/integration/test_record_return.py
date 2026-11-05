"""Integration tests for the record_return PostgreSQL function."""

from datetime import timedelta

import pytest
from psycopg.types.json import Jsonb


def get_return_test_data(conn):
    """
    Find a sale with an active employee and an active Supervisor
    from the same store.
    """

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                s.sale_id,
                s.store_id,
                s.sale_datetime,
                si.line_number,
                si.product_id,
                si.quantity,
                si.unit_price,
                creator.employee_id,
                supervisor.employee_id
            FROM sales AS s
            JOIN sale_items AS si
                ON si.sale_id = s.sale_id
            JOIN employees AS creator
                ON creator.store_id = s.store_id
                AND creator.is_active = true
            JOIN employees AS supervisor
                ON supervisor.store_id = s.store_id
                AND supervisor.is_active = true
            JOIN employee_roles AS er
                ON er.role_id = supervisor.role_id
                AND er.role_name = 'Supervisor'
            WHERE NOT EXISTS (
                SELECT 1
                FROM return_items AS ri
                WHERE ri.sale_id = s.sale_id
                  AND ri.sale_line_number = si.line_number
            )
            ORDER BY s.sale_id, si.line_number
            LIMIT 1;
            """
        )

        row = cursor.fetchone()

    if row is None:
        raise RuntimeError(
            "No suitable sale found for return tests"
        )

    return row


def call_record_return(
    conn,
    sale_id,
    creator_id,
    supervisor_id,
    return_datetime,
    items,
):
    """Call the record_return PostgreSQL function."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT record_return(
                %s,
                %s,
                %s,
                %s,
                %s
            );
            """,
            (
                sale_id,
                creator_id,
                supervisor_id,
                return_datetime,
                Jsonb(items),
            ),
        )

        return cursor.fetchone()[0]


def test_record_return_restocks_inventory(
    db_connection,
):
    (
        sale_id,
        store_id,
        sale_datetime,
        sale_line_number,
        product_id,
        sold_quantity,
        unit_price,
        creator_id,
        supervisor_id,
    ) = get_return_test_data(db_connection)

    return_quantity = 1
    return_datetime = sale_datetime + timedelta(days=1)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (store_id, product_id),
        )

        stock_before = cursor.fetchone()[0]

    return_id = call_record_return(
        db_connection,
        sale_id,
        creator_id,
        supervisor_id,
        return_datetime,
        [
            {
                "sale_line_number": sale_line_number,
                "quantity": return_quantity,
                "return_reason": "UNWANTED",
                "return_to_stock": True,
            }
        ],
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                total_amount,
                approved_by_employee_id
            FROM returns
            WHERE return_id = %s;
            """,
            (return_id,),
        )

        total_amount, approved_by = cursor.fetchone()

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

        cursor.execute(
            """
            SELECT
                im.movement_type,
                im.quantity
            FROM movement_returns AS mr
            JOIN inventory_movements AS im
                ON im.movement_id = mr.movement_id
            WHERE mr.return_id = %s;
            """,
            (return_id,),
        )

        movement_type, movement_quantity = (
            cursor.fetchone()
        )

    assert total_amount == unit_price * return_quantity
    assert approved_by == supervisor_id
    assert stock_after == stock_before + return_quantity
    assert movement_type == "RETURN"
    assert movement_quantity == return_quantity


def test_record_return_without_restocking(
    db_connection,
):
    (
        sale_id,
        store_id,
        sale_datetime,
        sale_line_number,
        product_id,
        sold_quantity,
        unit_price,
        creator_id,
        supervisor_id,
    ) = get_return_test_data(db_connection)

    return_datetime = sale_datetime + timedelta(days=1)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT stock_on_hand
            FROM inventory
            WHERE store_id = %s
              AND product_id = %s;
            """,
            (store_id, product_id),
        )

        stock_before = cursor.fetchone()[0]

    return_id = call_record_return(
        db_connection,
        sale_id,
        creator_id,
        supervisor_id,
        return_datetime,
        [
            {
                "sale_line_number": sale_line_number,
                "quantity": 1,
                "return_reason": "DAMAGED",
                "return_to_stock": False,
            }
        ],
    )

    with db_connection.cursor() as cursor:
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

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM movement_returns
            WHERE return_id = %s;
            """,
            (return_id,),
        )

        movement_count = cursor.fetchone()[0]

    assert stock_after == stock_before
    assert movement_count == 0


def test_record_return_rejects_over_return(
    db_connection,
):
    (
        sale_id,
        _,
        sale_datetime,
        sale_line_number,
        _,
        sold_quantity,
        _,
        creator_id,
        supervisor_id,
    ) = get_return_test_data(db_connection)

    return_datetime = sale_datetime + timedelta(days=1)

    with pytest.raises(Exception):
        call_record_return(
            db_connection,
            sale_id,
            creator_id,
            supervisor_id,
            return_datetime,
            [
                {
                    "sale_line_number": sale_line_number,
                    "quantity": sold_quantity + 1,
                    "return_reason": "UNWANTED",
                    "return_to_stock": True,
                }
            ],
        )


def test_record_return_rejects_non_supervisor(
    db_connection,
):
    (
        sale_id,
        store_id,
        sale_datetime,
        sale_line_number,
        _,
        _,
        _,
        creator_id,
        _,
    ) = get_return_test_data(db_connection)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT e.employee_id
            FROM employees AS e
            JOIN employee_roles AS er
                ON er.role_id = e.role_id
            WHERE e.store_id = %s
              AND e.is_active = true
              AND er.role_name <> 'Supervisor'
            LIMIT 1;
            """,
            (store_id,),
        )

        non_supervisor_id = cursor.fetchone()[0]

    with pytest.raises(Exception):
        call_record_return(
            db_connection,
            sale_id,
            creator_id,
            non_supervisor_id,
            sale_datetime + timedelta(days=1),
            [
                {
                    "sale_line_number": sale_line_number,
                    "quantity": 1,
                    "return_reason": "UNWANTED",
                    "return_to_stock": True,
                }
            ],
        )


def test_record_return_rejects_employee_from_other_store(
    db_connection,
):
    (
        sale_id,
        store_id,
        sale_datetime,
        sale_line_number,
        _,
        _,
        _,
        _,
        supervisor_id,
    ) = get_return_test_data(db_connection)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT employee_id
            FROM employees
            WHERE store_id <> %s
              AND is_active = true
            LIMIT 1;
            """,
            (store_id,),
        )

        other_store_employee_id = cursor.fetchone()[0]

    with pytest.raises(Exception):
        call_record_return(
            db_connection,
            sale_id,
            other_store_employee_id,
            supervisor_id,
            sale_datetime + timedelta(days=1),
            [
                {
                    "sale_line_number": sale_line_number,
                    "quantity": 1,
                    "return_reason": "UNWANTED",
                    "return_to_stock": True,
                }
            ],
        )
