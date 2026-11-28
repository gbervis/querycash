from datetime import datetime
import random

from faker import Faker
import psycopg

from synthetic_database.generators.customers import (
    MARKETING_OPT_IN_PROBABILITY,
    generate_birth_date,
)


CUSTOMER_MONTHLY_GROWTH_RATES = {
    "small": (0.02, 0.04),
    "medium": (0.05, 0.08),
    "large": (0.10, 0.15),
}

CUSTOMER_MONTHLY_INACTIVATION_RATE = 0.003

LOYALTY_REVIEW_MONTHS = {1, 4, 7, 10}

GOLD_PERCENTAGE = 0.01
PREMIUM_PERCENTAGE = 0.03

def get_active_customer_ids(
    conn: psycopg.Connection,
) -> list[int]:
    """Return the IDs of all active customers."""

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT customer_id
            FROM customers
            WHERE is_active = true
            ORDER BY customer_id
            """
        )

        return [row[0] for row in cur.fetchall()]


def generate_customer_data(
    effective_datetime: datetime,
    rng: random.Random,
    fake: Faker,
) -> dict:
    """Generate synthetic data for one new customer."""

    gender = rng.choice(["Female", "Male"])

    if gender == "Female":
        first_name = fake.first_name_female()
    else:
        first_name = fake.first_name_male()

    return {
        "first_name": first_name,
        "last_name": fake.last_name(),
        "birth_date": generate_birth_date(
            rng,
            effective_datetime,
        ),
        "gender": gender,
        "email": fake.email(),
        "phone": fake.phone_number(),
        "city": fake.city(),
        "postal_code": fake.postcode(),
        "marketing_opt_in": (
            rng.random() < MARKETING_OPT_IN_PROBABILITY
        ),
    }


def simulate_customer_registration(
    conn: psycopg.Connection,
    effective_datetime: datetime,
    rng: random.Random,
    fake: Faker | None = None,
) -> int:
    """Register one new synthetic customer."""

    if fake is None:
        fake = Faker("en_US")
        fake.seed_instance(
            rng.randint(0, 2**32 - 1)
        )

    customer = generate_customer_data(
        effective_datetime=effective_datetime,
        rng=rng,
        fake=fake,
    )

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT register_customer(
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            """,
            (
                customer["first_name"],
                customer["last_name"],
                customer["birth_date"],
                customer["gender"],
                customer["email"],
                customer["phone"],
                customer["city"],
                customer["postal_code"],
                customer["marketing_opt_in"],
                effective_datetime,
            ),
        )

        customer_id = cur.fetchone()[0]

    return customer_id

def simulate_customer_growth(
    conn: psycopg.Connection,
    effective_datetime: datetime,
    scale: str,
    rng: random.Random,
) -> int:
    """Register new customers based on the active customer population."""

    active_customer_ids = get_active_customer_ids(conn)
    active_customer_count = len(active_customer_ids)

    if active_customer_count == 0:
        return 0

    try:
        min_rate, max_rate = CUSTOMER_MONTHLY_GROWTH_RATES[scale]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported simulation scale: {scale}"
        ) from exc

    growth_rate = rng.uniform(min_rate, max_rate)

    new_customer_count = round(
        active_customer_count * growth_rate
    )

    if new_customer_count == 0:
        return 0

    fake = Faker("en_US")
    fake.seed_instance(
        rng.randint(0, 2**32 - 1)
    )

    for _ in range(new_customer_count):
        simulate_customer_registration(
            conn=conn,
            effective_datetime=effective_datetime,
            rng=rng,
            fake=fake,
        )

    return new_customer_count

def simulate_customer_inactivation(
    conn: psycopg.Connection,
    effective_datetime: datetime,
    rng: random.Random,
) -> int:
    """Randomly deactivate a small proportion of active customers."""

    active_customer_ids = get_active_customer_ids(conn)

    if not active_customer_ids:
        return 0

    inactive_customer_count = round(
        len(active_customer_ids)
        * CUSTOMER_MONTHLY_INACTIVATION_RATE
    )

    if inactive_customer_count == 0:
        return 0

    selected_customer_ids = rng.sample(
        active_customer_ids,
        k=min(
            inactive_customer_count,
            len(active_customer_ids),
        ),
    )

    with conn.cursor() as cur:
        for customer_id in selected_customer_ids:
            cur.execute(
                """
                SELECT deactivate_customer(%s, %s)
                """,
                (
                    customer_id,
                    effective_datetime,
                ),
            )

    return len(selected_customer_ids)


def simulate_customer_changes(
    conn: psycopg.Connection,
    effective_datetime: datetime,
    scale: str,
    rng: random.Random,
) -> dict[str, int]:
    """Simulate monthly customer inactivation and growth."""

    inactive_customers = simulate_customer_inactivation(
        conn=conn,
        effective_datetime=effective_datetime,
        rng=rng,
    )

    new_customers = simulate_customer_growth(
        conn=conn,
        effective_datetime=effective_datetime,
        scale=scale,
        rng=rng,
    )

    return {
        "new_customers": new_customers,
        "inactive_customers": inactive_customers,
    }

def simulate_loyalty_tier_review(
    conn: psycopg.Connection,
    effective_datetime: datetime,
) -> dict:
    """
    Review loyalty tiers based on cumulative customer spending.

    Among active customers with purchase history:
    - top 1% become Gold
    - top 3% become at least Silver

    Loyalty tiers can only move upwards.
    """

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                c.customer_id,
                lc.loyalty_tier,
                SUM(si.quantity * si.unit_price) AS total_spend
            FROM customers AS c
            JOIN loyalty_cards AS lc
                ON lc.customer_id = c.customer_id
               AND lc.is_active = true
            JOIN sales AS s
                ON s.loyalty_card_id = lc.card_id
            JOIN sale_items AS si
                ON si.sale_id = s.sale_id
            WHERE c.is_active = true
              AND s.sale_datetime < %s
            GROUP BY
                c.customer_id,
                lc.loyalty_tier
            ORDER BY
                total_spend DESC,
                c.customer_id
            """,
            (effective_datetime,),
        )

        customers = cursor.fetchall()

    if not customers:
        return {
            "silver_upgrades": 0,
            "gold_upgrades": 0,
        }

    customer_count = len(customers)

    gold_count = max(
        1,
        round(customer_count * GOLD_PERCENTAGE),
    )

    premium_count = max(
        gold_count,
        round(customer_count * PREMIUM_PERCENTAGE),
    )

    gold_customers = customers[:gold_count]
    silver_customers = customers[
        gold_count:premium_count
    ]

    gold_upgrades = 0
    silver_upgrades = 0

    with conn.cursor() as cursor:
        for customer_id, current_tier, _ in gold_customers:
            if current_tier != "Gold":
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
                        effective_datetime,
                    ),
                )

                gold_upgrades += 1

        for customer_id, current_tier, _ in silver_customers:
            if current_tier == "Bronze":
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
                        effective_datetime,
                    ),
                )

                silver_upgrades += 1

    return {
        "silver_upgrades": silver_upgrades,
        "gold_upgrades": gold_upgrades,
    }