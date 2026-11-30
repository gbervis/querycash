"""Integration tests for customer return simulation."""

import random
from datetime import datetime, time, timedelta

from synthetic_database.simulation.returns import (
    find_live_return_candidates,
    simulate_return,
    simulate_returns_day,
)


class AlwaysReturnRandom(random.Random):
    """Random generator that always selects a sale for return."""

    def random(self):
        return 0.0


def test_simulate_returns_day_creates_returns(
    db_connection,
):
    rng = AlwaysReturnRandom(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(sale_datetime)::date
            FROM sales;
            """
        )

        latest_sale_date = cursor.fetchone()[0]

    assert latest_sale_date is not None

    return_date = latest_sale_date

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM returns;
            """
        )

        returns_before = cursor.fetchone()[0]

    return_count = simulate_returns_day(
        db_connection,
        return_date,
        rng,
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM returns;
            """
        )

        returns_after = cursor.fetchone()[0]

    assert return_count > 0
    assert returns_after == returns_before + return_count


def test_simulate_returns_day_creates_valid_return_items(
    db_connection,
):
    rng = AlwaysReturnRandom(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(sale_datetime)::date
            FROM sales;
            """
        )

        return_date = cursor.fetchone()[0]

    return_count = simulate_returns_day(
        db_connection,
        return_date,
        rng,
    )

    assert return_count > 0

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM return_items AS ri
            JOIN sale_items AS si
                ON si.sale_id = ri.sale_id
                AND si.line_number = ri.sale_line_number
            WHERE ri.quantity > si.quantity;
            """
        )

        invalid_items = cursor.fetchone()[0]

    assert invalid_items == 0


def test_simulate_returns_day_uses_supervisor_approval(
    db_connection,
):
    rng = AlwaysReturnRandom(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COALESCE(MAX(return_id), 0)
            FROM returns;
            """
        )
        last_return_id = cursor.fetchone()[0]
    
        cursor.execute(
            """
            SELECT MAX(sale_datetime)::date
            FROM sales;
            """
        )
        return_date = cursor.fetchone()[0]

    return_count = simulate_returns_day(
        db_connection,
        return_date,
        rng,
    )

    assert return_count > 0

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM returns AS r
            JOIN employees AS e
                ON e.employee_id =
                    r.approved_by_employee_id
            JOIN employee_roles AS er
                ON er.role_id = e.role_id
            WHERE r.return_id > %s
              AND er.role_name <> 'Supervisor';
            """,
            (last_return_id,),
        )
    
        invalid_approvals = cursor.fetchone()[0]

    assert invalid_approvals == 0

def test_simulate_returns_day_respects_until_datetime(
    db_connection,
):
    rng = AlwaysReturnRandom(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(sale_datetime)::date
            FROM sales;
            """
        )
        return_date = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COALESCE(MAX(return_id), 0)
            FROM returns;
            """
        )
        previous_max_return_id = cursor.fetchone()[0]

    until_datetime = datetime.combine(
        return_date,
        time(hour=12),
    )

    simulate_returns_day(
        conn=db_connection,
        return_date=return_date,
        rng=rng,
        until_datetime=until_datetime,
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(return_datetime)
            FROM returns
            WHERE return_id > %s;
            """,
            (previous_max_return_id,),
        )

        latest_return = cursor.fetchone()[0]

    if latest_return is not None:
        assert latest_return <= until_datetime

def test_simulate_returns_day_before_return_window_creates_no_returns(
    db_connection,
):
    rng = AlwaysReturnRandom(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(sale_datetime)::date
            FROM sales;
            """
        )
        return_date = cursor.fetchone()[0]

    return_count = simulate_returns_day(
        conn=db_connection,
        return_date=return_date,
        rng=rng,
        until_datetime=datetime.combine(
            return_date,
            time(hour=8, minute=59),
        ),
    )

    assert return_count == 0

def test_simulate_returns_day_respects_datetime_window(
    db_connection,
):
    """Returns should only be created inside the requested time window."""

    rng = AlwaysReturnRandom(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MAX(sale_datetime)::date
            FROM sales;
            """
        )
        return_date = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COALESCE(MAX(return_id), 0)
            FROM returns;
            """
        )
        previous_max_return_id = cursor.fetchone()[0]

    from_datetime = datetime.combine(
        return_date,
        time(hour=12),
    )

    until_datetime = datetime.combine(
        return_date,
        time(hour=18),
    )

    simulate_returns_day(
        conn=db_connection,
        return_date=return_date,
        rng=rng,
        from_datetime=from_datetime,
        until_datetime=until_datetime,
    )

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                MIN(return_datetime),
                MAX(return_datetime)
            FROM returns
            WHERE return_id > %s;
            """,
            (previous_max_return_id,),
        )

        earliest_return, latest_return = cursor.fetchone()

    if earliest_return is not None:
        assert earliest_return > from_datetime

    if latest_return is not None:
        assert latest_return <= until_datetime

def test_simulate_return_creates_single_return(
    db_connection,
):
    rng = random.Random(42)

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                s.sale_id,
                s.store_id,
                s.sale_datetime
            FROM sales AS s
            WHERE EXISTS (
                SELECT 1
                FROM sale_items AS si
                WHERE si.sale_id = s.sale_id
            )
            ORDER BY s.sale_id
            LIMIT 1;
            """
        )

        sale_id, store_id, sale_datetime = cursor.fetchone()

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM returns;
            """
        )

        returns_before = cursor.fetchone()[0]

    created = simulate_return(
        conn=db_connection,
        sale_id=sale_id,
        store_id=store_id,
        return_datetime=sale_datetime,
        rng=rng,
    )

    assert created is True

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM returns;
            """
        )

        returns_after = cursor.fetchone()[0]

    assert returns_after == returns_before + 1

def test_find_live_return_candidates_returns_recent_eligible_sales(
    db_connection,
):
    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                s.store_id,
                MAX(s.sale_datetime)
            FROM sales AS s
            GROUP BY s.store_id
            ORDER BY MAX(s.sale_datetime) DESC
            LIMIT 1;
            """
        )

        store_id, latest_sale_datetime = cursor.fetchone()

    assert latest_sale_datetime is not None

    current_datetime = latest_sale_datetime.replace(
        microsecond=0
    ) + timedelta(seconds=1)

    candidates = find_live_return_candidates(
        conn=db_connection,
        store_id=store_id,
        current_datetime=current_datetime,
        lookback_hours=48,
    )

    assert candidates

    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM sales AS s
            WHERE s.sale_id = ANY(%s)
              AND s.store_id <> %s;
            """,
            (
                candidates,
                store_id,
            ),
        )

        wrong_store_count = cursor.fetchone()[0]

    assert wrong_store_count == 0
