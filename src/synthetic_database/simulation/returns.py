"""Synthetic customer return simulation."""

from datetime import date, datetime, time, timedelta
import random

import psycopg
from psycopg.types.json import Jsonb


RETURN_RATE = 0.02
RETURN_TIME_START = 9
RETURN_TIME_END = 20

RETURN_REASONS = (
    ("UNWANTED", True),
    ("WRONG_ITEM", True),
    ("DAMAGED", False),
    ("QUALITY_ISSUE", False),
)


def find_return_candidates(
    conn: psycopg.Connection,
    return_date: date,
) -> list[tuple]:
    """Find sales eligible for a customer return."""

    days_back = 2 if return_date.weekday() == 0 else 1
    sale_date = return_date - timedelta(days=days_back)

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                s.sale_id,
                s.store_id,
                s.sale_datetime
            FROM sales AS s
            WHERE s.sale_datetime >= %s
              AND s.sale_datetime < %s
              AND EXISTS (
                  SELECT 1
                  FROM sale_items AS si
                  WHERE si.sale_id = s.sale_id
                    AND si.quantity > COALESCE(
                        (
                            SELECT SUM(ri.quantity)
                            FROM return_items AS ri
                            WHERE ri.sale_id = si.sale_id
                              AND ri.sale_line_number = si.line_number
                        ),
                        0
                    )
              )
            ORDER BY s.sale_id;
            """,
            (
                datetime.combine(sale_date, time.min),
                datetime.combine(
                    sale_date + timedelta(days=1),
                    time.min,
                ),
            ),
        )

        return cursor.fetchall()

def find_live_return_candidates(
    conn: psycopg.Connection,
    store_id: int,
    current_datetime: datetime,
    lookback_hours: int = 48,
) -> list[int]:
    """Find recent sales eligible for a live customer return."""

    from_datetime = current_datetime - timedelta(
        hours=lookback_hours
    )

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT s.sale_id
            FROM sales AS s
            WHERE s.store_id = %s
              AND s.sale_datetime >= %s
              AND s.sale_datetime < %s
              AND EXISTS (
                  SELECT 1
                  FROM sale_items AS si
                  WHERE si.sale_id = s.sale_id
                    AND si.quantity > COALESCE(
                        (
                            SELECT SUM(ri.quantity)
                            FROM return_items AS ri
                            WHERE ri.sale_id = si.sale_id
                              AND ri.sale_line_number = si.line_number
                        ),
                        0
                    )
              )
            ORDER BY s.sale_id;
            """,
            (
                store_id,
                from_datetime,
                current_datetime,
            ),
        )

        return [
            row[0]
            for row in cursor.fetchall()
        ]


def simulate_return(
    conn: psycopg.Connection,
    sale_id: int,
    store_id: int,
    return_datetime: datetime,
    rng: random.Random,
) -> bool:
    """Simulate one customer return for an eligible sale."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                si.line_number,
                si.quantity
                    - COALESCE(
                        SUM(ri.quantity),
                        0
                    ) AS remaining_quantity
            FROM sale_items AS si
            LEFT JOIN return_items AS ri
                ON ri.sale_id = si.sale_id
                AND ri.sale_line_number = si.line_number
            WHERE si.sale_id = %s
            GROUP BY
                si.line_number,
                si.quantity
            HAVING si.quantity
                - COALESCE(
                    SUM(ri.quantity),
                    0
                ) > 0;
            """,
            (sale_id,),
        )

        available_lines = cursor.fetchall()

    if not available_lines:
        return False

    sale_line_number, remaining_quantity = rng.choice(
        available_lines
    )

    max_quantity = int(remaining_quantity)

    if max_quantity < 1:
        return False

    quantity = rng.randint(1, max_quantity)

    return_reason, return_to_stock = rng.choice(
        RETURN_REASONS
    )

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT e.employee_id
            FROM employees AS e
            WHERE e.store_id = %s
              AND e.is_active = true
            ORDER BY e.employee_id;
            """,
            (store_id,),
        )

        employees = [
            row[0]
            for row in cursor.fetchall()
        ]

        cursor.execute(
            """
            SELECT e.employee_id
            FROM employees AS e
            JOIN employee_roles AS er
                ON er.role_id = e.role_id
            WHERE e.store_id = %s
              AND e.is_active = true
              AND er.role_name = 'Supervisor'
            ORDER BY e.employee_id;
            """,
            (store_id,),
        )

        supervisors = [
            row[0]
            for row in cursor.fetchall()
        ]

    if not employees or not supervisors:
        return False

    created_by_employee_id = rng.choice(employees)
    approved_by_employee_id = rng.choice(supervisors)

    items = [
        {
            "sale_line_number": sale_line_number,
            "quantity": quantity,
            "return_reason": return_reason,
            "return_to_stock": return_to_stock,
        }
    ]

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
                created_by_employee_id,
                approved_by_employee_id,
                return_datetime,
                Jsonb(items),
            ),
        )

        cursor.fetchone()

    return True


def simulate_returns_day(
    conn: psycopg.Connection,
    return_date: date,
    rng: random.Random,
    from_datetime: datetime | None = None,
    until_datetime: datetime | None = None,
) -> int:
    """Simulate customer returns for one business day."""

    candidates = find_return_candidates(
        conn,
        return_date,
    )

    return_count = 0

    for sale_id, store_id, sale_datetime in candidates:
        if rng.random() >= RETURN_RATE:
            continue

        return_datetime = datetime.combine(
            return_date,
            time(
                hour=rng.randint(
                    RETURN_TIME_START,
                    RETURN_TIME_END,
                ),
                minute=rng.randint(0, 59),
                second=rng.randint(0, 59),
            ),
        )

        if (
            from_datetime is not None
            and return_datetime <= from_datetime
        ):
            continue

        if (
            until_datetime is not None
            and return_datetime > until_datetime
        ):
            continue

        created = simulate_return(
            conn=conn,
            sale_id=sale_id,
            store_id=store_id,
            return_datetime=return_datetime,
            rng=rng,
        )

        if created:
            return_count += 1

    return return_count
