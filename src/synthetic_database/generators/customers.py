from datetime import date, datetime

import psycopg
from faker import Faker

from synthetic_database.initialization import InitializationContext


INITIAL_CUSTOMER_COUNT = 5_000

MIN_CUSTOMER_AGE = 18
MAX_CUSTOMER_AGE = 85

MARKETING_OPT_IN_PROBABILITY = 0.35

INITIAL_LOYALTY_TIER = "Bronze"


def generate_birth_date(
    context: InitializationContext,
    simulation_start: datetime,
) -> date:
    """Generate a birth date for a customer aged 18 to 85."""

    age = context.rng.randint(
        MIN_CUSTOMER_AGE,
        MAX_CUSTOMER_AGE,
    )

    birth_year = simulation_start.year - age

    month = context.rng.randint(1, 12)
    day = context.rng.randint(1, 28)

    birth_date = date(
        birth_year,
        month,
        day,
    )

    # Ensure the customer is at least the selected age
    # at simulation start.
    if (
        birth_date.month,
        birth_date.day,
    ) > (
        simulation_start.month,
        simulation_start.day,
    ):
        birth_date = birth_date.replace(
            year=birth_date.year - 1
        )

    return birth_date


def load_initial_customers(
    conn: psycopg.Connection,
    context: InitializationContext,
    simulation_start: datetime,
    customer_count: int = INITIAL_CUSTOMER_COUNT,
) -> tuple[int, int]:
    """
    Generate customers and their initial loyalty cards.

    Not every registered customer is a loyalty member.
    """

    fake = Faker("en_US")

    # Faker has its own RNG, so it receives a deterministic seed
    # derived from the initialization context.
    fake.seed_instance(
        context.rng.randint(0, 2**32 - 1)
    )

    loyalty_card_count = 0

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        for _ in range(customer_count):

            gender = context.rng.choice(
                ["Female", "Male"]
            )

            if gender == "Female":
                first_name = fake.first_name_female()
            else:
                first_name = fake.first_name_male()

            last_name = fake.last_name()

            birth_date = generate_birth_date(
                context,
                simulation_start,
            )

            email = fake.email()
            phone = fake.phone_number()
            city = fake.city()
            postal_code = fake.postcode()

            marketing_opt_in = (
                context.rng.random()
                < MARKETING_OPT_IN_PROBABILITY
            )

            created_at = context.advance()

            cur.execute(
                """
                INSERT INTO customers (
                    first_name,
                    last_name,
                    birth_date,
                    gender,
                    email,
                    phone,
                    city,
                    postal_code,
                    marketing_opt_in,
                    is_active,
                    created_at,
                    created_by
                )
                VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                RETURNING customer_id
                """,
                (
                    first_name,
                    last_name,
                    birth_date,
                    gender,
                    email,
                    phone,
                    city,
                    postal_code,
                    marketing_opt_in,
                    True,
                    created_at,
                    created_by,
                ),
            )

            customer_id = cur.fetchone()[0]

            issued_at = context.advance()

            cur.execute(
                """
                INSERT INTO loyalty_cards (
                    customer_id,
                    issued_at,
                    expires_at,
                    is_active,
                    loyalty_tier,
                    created_at,
                    created_by
                )
                VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s
                )
                """,
                (
                    customer_id,
                    issued_at,
                    None,
                    True,
                    INITIAL_LOYALTY_TIER,
                    issued_at,
                    created_by,
                ),
            )

            loyalty_card_count += 1

    return (
        customer_count,
        loyalty_card_count,
    )
