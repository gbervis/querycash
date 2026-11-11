import psycopg

from faker import Faker

from synthetic_database.generators.employees import (
    STAFFING,
    generate_birth_date,
    generate_contract,
)

# Maximum monthly employee turnover rate.
# The actual rate is randomly generated and skewed toward zero.
EMPLOYEE_MONTHLY_TURNOVER_MAX = 0.02


# Monthly workforce growth by simulation scale.
EMPLOYEE_MONTHLY_GROWTH_RATES = {
    "small": (0.000, 0.005),
    "medium": (0.005, 0.010),
    "large": (0.010, 0.020),
}


# Probability that a management vacancy is filled
# through an internal promotion.
INTERNAL_PROMOTION_PROBABILITY = 0.70


# Roles eligible for promotion into each management position.
PROMOTION_PATHS = {
    "Store Manager": [
        "Assistant Manager",
    ],
    "Assistant Manager": [
        "Supervisor",
    ],
    "Supervisor": [
        "Customer Service",
        "Stock Assistant",
        "Cashier",
        "Online Picker",
    ],
}


def generate_turnover_rate(rng) -> float:
    """
    Generate a monthly employee turnover rate.

    The rate ranges from 0% to 2%, with values closer to zero
    being more likely.
    """

    return (
        rng.betavariate(1, 4)
        * EMPLOYEE_MONTHLY_TURNOVER_MAX
    )


def select_departing_employees(
    conn: psycopg.Connection,
    rng,
) -> list[tuple[int, int, int, str]]:
    """
    Select employees leaving during the current month.

    Turnover is calculated independently for each active store.

    Returns:
        A list of tuples containing:
        (employee_id, store_id, role_id, role_name)
    """

    departing_employees = []

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT store_id
            FROM stores
            WHERE is_active = true
            ORDER BY store_id
            """
        )

        store_ids = [
            row[0]
            for row in cur.fetchall()
        ]

        for store_id in store_ids:
            cur.execute(
                """
                SELECT
                    e.employee_id,
                    e.store_id,
                    e.role_id,
                    er.role_name
                FROM employees e
                JOIN employee_roles er
                    ON er.role_id = e.role_id
                WHERE e.store_id = %s
                  AND e.is_active = true
                ORDER BY e.employee_id
                """,
                (store_id,),
            )

            employees = cur.fetchall()

            if not employees:
                continue

            turnover_rate = generate_turnover_rate(rng)

            departure_count = round(
                len(employees) * turnover_rate
            )

            if departure_count == 0:
                continue

            selected = rng.sample(
                employees,
                k=min(
                    departure_count,
                    len(employees),
                ),
            )

            departing_employees.extend(selected)

    return departing_employees

def terminate_employees(
    conn: psycopg.Connection,
    departing_employees: list[tuple[int, int, int, str]],
    event_datetime,
) -> int:
    """Terminate selected employees and close their active contracts."""

    if not departing_employees:
        return 0

    with conn.cursor() as cur:
        for (
            employee_id,
            _store_id,
            _role_id,
            _role_name,
        ) in departing_employees:

            cur.execute(
                """
                SELECT terminate_employee(
                    %s::bigint,
                    %s::timestamp
                )
                """,
                (
                    employee_id,
                    event_datetime,
                ),
            )

    return len(departing_employees)


def simulate_employee_turnover(
    conn: psycopg.Connection,
    rng,
    fake: Faker,
    event_datetime,
) -> dict[str, int]:
    """
    Simulate monthly employee turnover and vacancy replacement.

    Departing employees are terminated first. Each resulting vacancy
    is then filled through internal promotion or external hiring.

    Returns:
        A dictionary containing employee lifecycle metrics.
    """

    departing_employees = select_departing_employees(
        conn,
        rng,
    )

    terminate_employees(
        conn,
        departing_employees,
        event_datetime,
    )

    external_hires = 0
    internal_promotions = 0

    for (
        _employee_id,
        store_id,
        role_id,
        role_name,
    ) in departing_employees:

        (
            vacancy_hires,
            vacancy_promotions,
        ) = fill_vacancy(
            conn,
            rng,
            fake,
            store_id,
            role_id,
            role_name,
            event_datetime,
        )

        external_hires += vacancy_hires
        internal_promotions += vacancy_promotions

    return {
        "departures": len(departing_employees),
        "external_hires": external_hires,
        "internal_promotions": internal_promotions,
    }

def stochastic_round(
    value: float,
    rng,
) -> int:
    """
    Round a positive value probabilistically while preserving
    its expected value over repeated simulations.
    """

    integer_part = int(value)
    fractional_part = value - integer_part

    if rng.random() < fractional_part:
        return integer_part + 1

    return integer_part

def simulate_workforce_growth(
    conn: psycopg.Connection,
    rng,
    fake: Faker,
    scale: str,
    event_datetime,
) -> int:
    """
    Simulate monthly workforce growth.

    Growth is calculated independently for each active store.
    New positions are distributed across roles according to the
    store's staffing structure.

    Returns:
        The number of new employees hired for workforce growth.
    """

    minimum_rate, maximum_rate = (
        EMPLOYEE_MONTHLY_GROWTH_RATES[scale]
    )

    growth_hires = 0

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                store_id,
                store_format
            FROM stores
            WHERE is_active = true
            ORDER BY store_id
            """
        )

        stores = cur.fetchall()

        cur.execute(
            """
            SELECT
                role_id,
                role_name
            FROM employee_roles
            ORDER BY role_id
            """
        )

        role_ids = {
            role_name: role_id
            for role_id, role_name in cur.fetchall()
        }

    for store_id, store_format in stores:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM employees
                WHERE store_id = %s
                  AND is_active = true
                """,
                (store_id,),
            )

            active_employee_count = cur.fetchone()[0]

        if active_employee_count == 0:
            continue

        growth_rate = rng.uniform(
            minimum_rate,
            maximum_rate,
        )

        expected_growth = (
            active_employee_count * growth_rate
        )
        
        new_position_count = stochastic_round(
            expected_growth,
            rng,
        )

        if new_position_count == 0:
            continue

        staffing = STAFFING[store_format]

        role_names = list(staffing.keys())
        role_weights = list(staffing.values())

        selected_roles = rng.choices(
            role_names,
            weights=role_weights,
            k=new_position_count,
        )

        for role_name in selected_roles:
            hire_external_employee(
                conn,
                rng,
                fake,
                store_id,
                role_ids[role_name],
                role_name,
                event_datetime,
            )

            growth_hires += 1

    return growth_hires

# simulate_employee_changes()
#         │
#         ├── simulate_employee_turnover()
#         │       │
#         │       ├── select departures
#         │       ├── terminate
#         │       └── fill vacancies
#         │               ├── promotion
#         │               └── external hire
#         │
#         └── simulate_workforce_growth()
#                 └── external hires
def simulate_employee_changes(
    conn: psycopg.Connection,
    rng,
    scale: str,
    event_datetime,
) -> dict[str, int]:
    """
    Simulate monthly employee lifecycle changes.

    The monthly event includes:
    - employee turnover,
    - vacancy replacement,
    - internal promotions,
    - workforce growth.

    Returns:
        A dictionary containing employee lifecycle metrics.
    """

    fake = Faker("en_US")

    fake.seed_instance(
        rng.randint(0, 2**32 - 1)
    )

    turnover_metrics = simulate_employee_turnover(
        conn,
        rng,
        fake,
        event_datetime,
    )

    growth_hires = simulate_workforce_growth(
        conn,
        rng,
        fake,
        scale,
        event_datetime,
    )

    return {
        "departures": turnover_metrics["departures"],
        "replacement_hires": turnover_metrics["external_hires"],
        "internal_promotions": turnover_metrics[
            "internal_promotions"
        ],
        "growth_hires": growth_hires,
    }

def hire_external_employee(
    conn: psycopg.Connection,
    rng,
    fake: Faker,
    store_id: int,
    role_id: int,
    role_name: str,
    event_datetime,
) -> int:
    """Generate and hire a new external employee."""

    gender = rng.choice(
        ["Female", "Male"]
    )

    if gender == "Female":
        first_name = fake.first_name_female()
    else:
        first_name = fake.first_name_male()

    last_name = fake.last_name()

    birth_date = generate_birth_date(
        rng,
        event_datetime.date(),
    )

    (
        contract_type,
        annual_salary,
        weekly_hours,
    ) = generate_contract(
        rng,
        role_name,
    )

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT hire_employee(
                %s::varchar,
                %s::varchar,
                %s::date,
                %s::varchar,
                %s::bigint,
                %s::bigint,
                %s::timestamp,
                %s::varchar,
                %s::decimal,
                %s::decimal
            )
            """,
            (
                first_name,
                last_name,
                birth_date,
                gender,
                store_id,
                role_id,
                event_datetime,
                contract_type,
                annual_salary,
                weekly_hours,
            ),
        )

        employee_id = cur.fetchone()[0]

    return employee_id

def promote_internal_employee(
    conn: psycopg.Connection,
    rng,
    store_id: int,
    vacancy_role_id: int,
    vacancy_role_name: str,
    event_datetime,
) -> tuple[int, int, str] | None:
    """
    Promote an eligible employee to fill a vacancy.

    Returns:
        A tuple containing the promoted employee's previous
        (role_id, role_name) and employee_id as:
        (employee_id, previous_role_id, previous_role_name).

        Returns None when no eligible internal candidate exists.
    """

    eligible_roles = PROMOTION_PATHS.get(
        vacancy_role_name,
    )

    if not eligible_roles:
        return None

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                e.employee_id,
                e.role_id,
                er.role_name
            FROM employees e
            JOIN employee_roles er
                ON er.role_id = e.role_id
            WHERE e.store_id = %s
              AND e.is_active = true
              AND er.role_name = ANY(%s)
            ORDER BY e.employee_id
            """,
            (
                store_id,
                eligible_roles,
            ),
        )

        candidates = cur.fetchall()

    if not candidates:
        return None

    (
        employee_id,
        previous_role_id,
        previous_role_name,
    ) = rng.choice(candidates)

    (
        contract_type,
        annual_salary,
        weekly_hours,
    ) = generate_contract(
        rng,
        vacancy_role_name,
    )

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT promote_employee(
                %s::bigint,
                %s::bigint,
                %s::timestamp,
                %s::varchar,
                %s::decimal,
                %s::decimal
            )
            """,
            (
                employee_id,
                vacancy_role_id,
                event_datetime,
                contract_type,
                annual_salary,
                weekly_hours,
            ),
        )

    return (
        employee_id,
        previous_role_id,
        previous_role_name,
    )

def fill_vacancy(
    conn: psycopg.Connection,
    rng,
    fake: Faker,
    store_id: int,
    role_id: int,
    role_name: str,
    event_datetime,
) -> tuple[int, int]:
    """
    Fill an employee vacancy through internal promotion or external hiring.

    Management vacancies have a 70% chance of being filled through
    internal promotion when an eligible candidate exists.

    Internal promotions create a new vacancy in the promoted employee's
    previous role, which is filled recursively.

    Returns:
        A tuple containing:
        (external_hires, internal_promotions)
    """

    external_hires = 0
    internal_promotions = 0

    eligible_for_promotion = role_name in PROMOTION_PATHS

    use_internal_promotion = (
        eligible_for_promotion
        and rng.random() < INTERNAL_PROMOTION_PROBABILITY
    )

    if use_internal_promotion:
        promotion = promote_internal_employee(
            conn,
            rng,
            store_id,
            role_id,
            role_name,
            event_datetime,
        )

        if promotion is not None:
            (
                _employee_id,
                previous_role_id,
                previous_role_name,
            ) = promotion

            internal_promotions += 1

            (
                cascade_hires,
                cascade_promotions,
            ) = fill_vacancy(
                conn,
                rng,
                fake,
                store_id,
                previous_role_id,
                previous_role_name,
                event_datetime,
            )

            external_hires += cascade_hires
            internal_promotions += cascade_promotions

            return (
                external_hires,
                internal_promotions,
            )

    # Operational vacancies, failed internal promotions,
    # and the 30% external-hiring path end here.
    hire_external_employee(
        conn,
        rng,
        fake,
        store_id,
        role_id,
        role_name,
        event_datetime,
    )

    external_hires += 1

    return (
        external_hires,
        internal_promotions,
    )
