from datetime import date, datetime, timedelta

import psycopg
from faker import Faker

from synthetic_database.initialization import InitializationContext


# Number of employees by role and store format.
STAFFING = {
    "Convenience": {
        "Store Manager": 1,
        "Assistant Manager": 1,
        "Supervisor": 1,
        "Cashier": 4,
        "Stock Assistant": 3,
        "Customer Service": 1,
        "Online Picker": 1,
    },
    "Medium Supermarket": {
        "Store Manager": 1,
        "Assistant Manager": 2,
        "Supervisor": 3,
        "Cashier": 12,
        "Stock Assistant": 8,
        "Customer Service": 3,
        "Online Picker": 6,
    },
    "Large Supermarket": {
        "Store Manager": 1,
        "Assistant Manager": 3,
        "Supervisor": 6,
        "Cashier": 24,
        "Stock Assistant": 16,
        "Customer Service": 6,
        "Online Picker": 14,
    },
}


# Probability of receiving a full-time contract.
FULL_TIME_PROBABILITY = {
    "Store Manager": 1.00,
    "Assistant Manager": 1.00,
    "Supervisor": 0.90,
    "Customer Service": 0.70,
    "Stock Assistant": 0.60,
    "Online Picker": 0.55,
    "Cashier": 0.50,
}


# Full-time equivalent annual salary:
# role -> (mean salary, allowed variation)
SALARY_CONFIG = {
    "Store Manager": (70_000, 0.15),
    "Assistant Manager": (52_000, 0.12),
    "Supervisor": (42_000, 0.12),
    "Customer Service": (36_000, 0.10),
    "Stock Assistant": (34_000, 0.10),
    "Online Picker": (35_000, 0.10),
    "Cashier": (32_000, 0.10),
}


def random_date(
    context: InitializationContext,
    start_date: date,
    end_date: date,
) -> date:
    """Generate a reproducible random date within a range."""

    days = (end_date - start_date).days

    if days <= 0:
        return start_date

    return start_date + timedelta(
        days=context.rng.randint(0, days)
    )


def generate_birth_date(
    context: InitializationContext,
    hire_date: date,
) -> date:
    """Generate a birth date for an employee aged 18 to 60 at hire."""

    age = context.rng.randint(18, 60)

    year = hire_date.year - age
    month = context.rng.randint(1, 12)

    # Using 1-28 avoids invalid dates such as February 30.
    day = context.rng.randint(1, 28)

    return date(
        year,
        month,
        day,
    )


def generate_contract(
    context: InitializationContext,
    role_name: str,
) -> tuple[str, float, float]:
    """Generate contract type, annual salary and weekly hours."""

    full_time_probability = FULL_TIME_PROBABILITY[role_name]

    if context.rng.random() < full_time_probability:
        contract_type = "full-time"
        weekly_hours = 40.0

    else:
        contract_type = "part_time"
        weekly_hours = float(
            context.rng.choice([20, 30])
        )

    mean_salary, variation = SALARY_CONFIG[role_name]

    minimum_salary = mean_salary * (1 - variation)
    maximum_salary = mean_salary * (1 + variation)

    full_time_salary = context.rng.uniform(
        minimum_salary,
        maximum_salary,
    )

    annual_salary = (
        full_time_salary
        * weekly_hours
        / 40
    )

    return (
        contract_type,
        round(annual_salary, 2),
        weekly_hours,
    )


def load_initial_employees(
    conn: psycopg.Connection,
    context: InitializationContext,
    simulation_start: datetime,
    store_ids: dict[str, int],
    role_ids: dict[str, int],
) -> int:
    """Generate the employees and contracts existing at simulation start."""

    fake = Faker("en_US")

    # Faker uses its own RNG, so it receives a deterministic seed
    # derived from the initialization context.
    fake.seed_instance(
        context.rng.randint(0, 2**32 - 1)
    )

    employee_count = 0

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                store_id,
                store_name,
                store_format,
                opening_date
            FROM stores
            WHERE store_id = ANY(%s)
            ORDER BY store_id
            """,
            (list(store_ids.values()),),
        )

        stores = cur.fetchall()

        for (
            store_id,
            store_name,
            store_format,
            opening_date,
        ) in stores:

            staffing = STAFFING[store_format]

            for role_name, quantity in staffing.items():

                for _ in range(quantity):

                    # Existing employees may have joined at any point
                    # between the store opening and simulation start.
                    hire_date = random_date(
                        context,
                        opening_date,
                        simulation_start.date(),
                    )

                    birth_date = generate_birth_date(
                        context,
                        hire_date,
                    )

                    gender = context.rng.choice(
                        ["Female", "Male"]
                    )

                    if gender == "Female":
                        first_name = fake.first_name_female()
                    else:
                        first_name = fake.first_name_male()

                    last_name = fake.last_name()

                    created_at = context.advance()

                    cur.execute(
                        """
                        INSERT INTO employees (
                            first_name,
                            last_name,
                            birth_date,
                            gender,
                            store_id,
                            role_id,
                            hire_date,
                            termination_date,
                            is_active,
                            created_at,
                            created_by
                        )
                        VALUES (
                            %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s
                        )
                        RETURNING employee_id
                        """,
                        (
                            first_name,
                            last_name,
                            birth_date,
                            gender,
                            store_id,
                            role_ids[role_name],
                            hire_date,
                            None,
                            True,
                            created_at,
                            created_by,
                        ),
                    )

                    employee_id = cur.fetchone()[0]

                    (
                        contract_type,
                        annual_salary,
                        weekly_hours,
                    ) = generate_contract(
                        context,
                        role_name,
                    )

                    contract_created_at = context.advance()
                    
                    cur.execute(
                        """
                        INSERT INTO employment_contracts (
                            employee_id,
                            role_id,
                            contract_type,
                            annual_salary,
                            weekly_hours,
                            start_date,
                            end_date,
                            created_at,
                            created_by
                        )
                        VALUES (
                            %s, %s, %s, %s,
                            %s, %s, %s, %s, %s
                        )
                        """,
                        (
                            employee_id,
                            role_ids[role_name],
                            contract_type,
                            annual_salary,
                            weekly_hours,
                            hire_date,
                            None,
                            contract_created_at,
                            created_by,
                        ),
                    )

                    employee_count += 1

    return employee_count