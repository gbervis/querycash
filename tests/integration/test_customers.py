from datetime import datetime, timedelta

import psycopg
import pytest

import random

from synthetic_database.simulation.customers import (
    simulate_customer_changes,
    simulate_customer_growth,
    simulate_customer_inactivation,
    simulate_customer_registration,
    simulate_loyalty_tier_review,
)

def test_register_customer_creates_customer_and_loyalty_card(
    db_connection: psycopg.Connection,
):
    registered_at = datetime(2021, 6, 1, 8, 0)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT register_customer(
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            """,
            (
                "John",
                "Smith",
                "1990-05-15",
                "Male",
                "john.smith@example.com",
                "555-0100",
                "Boston",
                "02108",
                True,
                registered_at,
            ),
        )

        customer_id = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                first_name,
                last_name,
                is_active,
                created_at,
                created_by
            FROM customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        )

        customer = cur.fetchone()

        assert customer[0] == "John"
        assert customer[1] == "Smith"
        assert customer[2] is True
        assert customer[3] == registered_at
        assert customer[4] == "test_runner"

        cur.execute(
            """
            SELECT
                loyalty_tier,
                is_active,
                issued_at,
                created_at,
                created_by
            FROM loyalty_cards
            WHERE customer_id = %s
            """,
            (customer_id,),
        )

        card = cur.fetchone()

        assert card is not None
        assert card[0] == "Bronze"
        assert card[1] is True
        assert card[2] == registered_at
        assert card[3] == registered_at
        assert card[4] == "test_runner"


def test_deactivate_customer_deactivates_customer_and_card(
    db_connection: psycopg.Connection,
):
    registered_at = datetime(2021, 6, 1, 8, 0)
    deactivated_at = datetime(2021, 7, 1, 8, 0)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT register_customer(
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            """,
            (
                "Jane",
                "Doe",
                "1985-10-20",
                "Female",
                "jane.doe@example.com",
                "555-0200",
                "Chicago",
                "60601",
                False,
                registered_at,
            ),
        )

        customer_id = cur.fetchone()[0]

        cur.execute(
            """
            SELECT deactivate_customer(%s, %s)
            """,
            (customer_id, deactivated_at),
        )

        cur.execute(
            """
            SELECT
                is_active,
                updated_at,
                updated_by
            FROM customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        )

        customer = cur.fetchone()

        assert customer[0] is False
        assert customer[1] == deactivated_at
        assert customer[2] == "test_runner"

        cur.execute(
            """
            SELECT
                is_active,
                updated_at,
                updated_by
            FROM loyalty_cards
            WHERE customer_id = %s
            """,
            (customer_id,),
        )

        card = cur.fetchone()

        assert card[0] is False
        assert card[1] == deactivated_at
        assert card[2] == "test_runner"


def test_deactivate_customer_rejects_nonexistent_customer(
    db_connection: psycopg.Connection,
):
    with pytest.raises(
        psycopg.errors.RaiseException,
        match="Active customer .* not found",
    ):
        with db_connection.cursor() as cur:
            cur.execute(
                """
                SELECT deactivate_customer(%s, %s)
                """,
                (999_999_999, datetime(2021, 7, 1, 8, 0)),
            )

def test_simulate_customer_registration_creates_customer_and_loyalty_card(
    db_connection: psycopg.Connection,
):
    effective_datetime = datetime(2021, 6, 15, 14, 30)
    rng = random.Random(42)

    customer_id = simulate_customer_registration(
        conn=db_connection,
        effective_datetime=effective_datetime,
        rng=rng,
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                is_active,
                created_at
            FROM customers
            WHERE customer_id = %s
            """,
            (customer_id,),
        )

        customer = cur.fetchone()

        cur.execute(
            """
            SELECT
                loyalty_tier,
                is_active,
                issued_at
            FROM loyalty_cards
            WHERE customer_id = %s
            """,
            (customer_id,),
        )

        card = cur.fetchone()

    assert customer is not None
    assert customer[0] is True
    assert customer[1] == effective_datetime

    assert card is not None
    assert card[0] == "Bronze"
    assert card[1] is True
    assert card[2] == effective_datetime

def test_simulate_customer_growth_creates_customers_and_cards(
    db_connection: psycopg.Connection,
    next_simulation_month,
):
    effective_datetime = (
        next_simulation_month
        + timedelta(hours=8)
    )
    rng = random.Random(42)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM customers
            WHERE is_active = true
            """
        )
        active_before = cur.fetchone()[0]

    created = simulate_customer_growth(
        conn=db_connection,
        effective_datetime=effective_datetime,
        scale="small",
        rng=rng,
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM customers
            WHERE is_active = true
            """
        )
        active_after = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM loyalty_cards
            WHERE issued_at = %s
              AND is_active = true
              AND loyalty_tier = 'Bronze'
            """,
            (effective_datetime,),
        )
        new_cards = cur.fetchone()[0]

    assert created > 0
    assert active_after == active_before + created
    assert new_cards == created


def test_simulate_customer_inactivation_deactivates_customers_and_cards(
    db_connection: psycopg.Connection,
):
    effective_datetime = datetime(2021, 8, 2, 9, 0)
    rng = random.Random(42)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM customers
            WHERE is_active = true
            """
        )
        active_before = cur.fetchone()[0]

    deactivated = simulate_customer_inactivation(
        conn=db_connection,
        effective_datetime=effective_datetime,
        rng=rng,
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM customers
            WHERE is_active = true
            """
        )
        active_after = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM customers
            WHERE is_active = false
              AND updated_at = %s
            """,
            (effective_datetime,),
        )
        inactive_customers = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM loyalty_cards
            WHERE is_active = false
              AND updated_at = %s
            """,
            (effective_datetime,),
        )
        inactive_cards = cur.fetchone()[0]

    assert deactivated > 0
    assert active_after == active_before - deactivated
    assert inactive_customers == deactivated
    assert inactive_cards == deactivated


def test_simulate_customer_changes_returns_monthly_results(
    db_connection: psycopg.Connection,
):
    effective_datetime = datetime(2021, 9, 1, 8, 0)
    rng = random.Random(42)

    result = simulate_customer_changes(
        conn=db_connection,
        effective_datetime=effective_datetime,
        scale="small",
        rng=rng,
    )

    assert result["new_customers"] > 0
    assert result["inactive_customers"] > 0

def test_loyalty_tier_cannot_be_downgraded(
    db_connection,
):
    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT customer_id
            FROM loyalty_cards
            WHERE is_active = true
            LIMIT 1
            """
        )

        customer_id = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT change_loyalty_tier(
                %s::bigint,
                %s::varchar,
                %s::timestamp
            )
            """,
            (
                customer_id,
                "Gold",
                datetime(2021, 4, 1, 9, 0),
            ),
        )

        cursor.execute(
            """
            SELECT change_loyalty_tier(
                %s::bigint,
                %s::varchar,
                %s::timestamp
            )
            """,
            (
                customer_id,
                "Silver",
                datetime(2021, 7, 1, 9, 0),
            ),
        )

        cursor.execute(
            """
            SELECT loyalty_tier
            FROM loyalty_cards
            WHERE customer_id = %s
              AND is_active = true
            """,
            (customer_id,),
        )

        tier = cursor.fetchone()[0]

    assert tier == "Gold"

def test_loyalty_tier_rejects_invalid_tier(
    db_connection,
):
    with db_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT customer_id
            FROM loyalty_cards
            WHERE is_active = true
            LIMIT 1
            """
        )

        customer_id = cursor.fetchone()[0]

        with pytest.raises(
            psycopg.errors.RaiseException
        ):
            cursor.execute(
                """
                SELECT change_loyalty_tier(
                    %s::bigint,
                    %s::varchar,
                    %s::timestamp
                )
                """,
                (
                    customer_id,
                    "Diamond",
                    datetime(2021, 4, 1, 9, 0),
                ),
            )

def test_loyalty_review_does_not_repeat_upgrades(
    db_connection,
):
    effective_datetime = datetime(2021, 4, 1, 9, 0)

    simulate_loyalty_tier_review(
        conn=db_connection,
        effective_datetime=effective_datetime,
    )

    second_result = simulate_loyalty_tier_review(
        conn=db_connection,
        effective_datetime=effective_datetime,
    )

    assert second_result["silver_upgrades"] == 0
    assert second_result["gold_upgrades"] == 0
