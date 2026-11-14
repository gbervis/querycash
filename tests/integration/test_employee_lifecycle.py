from datetime import timedelta

import pytest

import random

from faker import Faker

from synthetic_database.simulation.employees import (
    simulate_employee_changes,
    simulate_employee_turnover,
    simulate_workforce_growth,
    stochastic_round,
)

def test_stochastic_round_can_round_fraction_up():
    rng = random.Random(1)

    result = stochastic_round(
        0.5,
        rng,
    )

    assert result == 1

def test_stochastic_round_can_round_fraction_down():
    rng = random.Random(2)

    result = stochastic_round(
        0.5,
        rng,
    )

    assert result == 0

def test_terminate_employee_closes_employee_and_contract(
    db_connection,
    next_simulation_month,
):
    """Terminating an employee closes both employee and active contract."""

    event_datetime = (
        next_simulation_month
        + timedelta(hours=10)
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT employee_id
            FROM employees
            WHERE is_active = true
            ORDER BY employee_id
            LIMIT 1
            """
        )

        employee_id = cur.fetchone()[0]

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

        cur.execute(
            """
            SELECT
                is_active,
                termination_date,
                updated_at
            FROM employees
            WHERE employee_id = %s
            """,
            (employee_id,),
        )

        (
            is_active,
            termination_date,
            updated_at,
        ) = cur.fetchone()

        assert is_active is False
        assert termination_date == event_datetime.date()
        assert updated_at == event_datetime

        cur.execute(
            """
            SELECT
                end_date,
                updated_at
            FROM employment_contracts
            WHERE employee_id = %s
            ORDER BY contract_id DESC
            LIMIT 1
            """,
            (employee_id,),
        )

        (
            contract_end_date,
            contract_updated_at,
        ) = cur.fetchone()

        assert contract_end_date == event_datetime.date()
        assert contract_updated_at == event_datetime


def test_terminate_employee_rejects_second_termination(
    db_connection,
    next_simulation_month,
):
    """An already terminated employee cannot be terminated again."""

    event_datetime = (
        next_simulation_month
        + timedelta(hours=10)
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT employee_id
            FROM employees
            WHERE is_active = true
            ORDER BY employee_id
            LIMIT 1
            """
        )

        employee_id = cur.fetchone()[0]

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

        with pytest.raises(
            Exception,
            match="does not exist or is already inactive",
        ):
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

def test_hire_employee_creates_employee_and_contract(
    db_connection,
    next_simulation_month,
):
    """Hiring an employee creates both employee and initial contract."""

    event_datetime = (
        next_simulation_month
        + timedelta(hours=10)
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                s.store_id,
                er.role_id
            FROM stores s
            CROSS JOIN employee_roles er
            WHERE s.is_active = true
              AND er.role_name = 'Cashier'
            ORDER BY s.store_id
            LIMIT 1
            """
        )

        store_id, role_id = cur.fetchone()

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
                "Test",
                "Employee",
                "1995-06-15",
                "Female",
                store_id,
                role_id,
                event_datetime,
                "full-time",
                32_000.00,
                40.0,
            ),
        )

        employee_id = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                first_name,
                last_name,
                store_id,
                role_id,
                hire_date,
                termination_date,
                is_active,
                created_at
            FROM employees
            WHERE employee_id = %s
            """,
            (employee_id,),
        )

        employee = cur.fetchone()

        assert employee == (
            "Test",
            "Employee",
            store_id,
            role_id,
            event_datetime.date(),
            None,
            True,
            event_datetime,
        )

        cur.execute(
            """
            SELECT
                role_id,
                contract_type,
                annual_salary,
                weekly_hours,
                start_date,
                end_date,
                created_at
            FROM employment_contracts
            WHERE employee_id = %s
            """,
            (employee_id,),
        )

        contract = cur.fetchone()

        assert contract[0] == role_id
        assert contract[1] == "full-time"
        assert float(contract[2]) == 32_000.00
        assert float(contract[3]) == 40.0
        assert contract[4] == event_datetime.date()
        assert contract[5] is None
        assert contract[6] == event_datetime


def test_promote_employee_updates_role_and_contract_history(
    db_connection,
    next_simulation_month,
):
    """Promoting an employee updates the role and preserves contract history."""

    event_datetime = (
        next_simulation_month
        + timedelta(hours=10)
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                e.employee_id,
                e.role_id,
                supervisor.role_id
            FROM employees e
            JOIN employee_roles current_rol
                ON current_rol.role_id = e.role_id
            CROSS JOIN employee_roles supervisor
            WHERE e.is_active = true
              AND current_rol.role_name = 'Cashier'
              AND supervisor.role_name = 'Supervisor'
            ORDER BY e.employee_id
            LIMIT 1
            """
        )

        (
            employee_id,
            old_role_id,
            new_role_id,
        ) = cur.fetchone()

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
                new_role_id,
                event_datetime,
                "full-time",
                42_000.00,
                40.0,
            ),
        )

        cur.execute(
            """
            SELECT
                role_id,
                is_active,
                updated_at
            FROM employees
            WHERE employee_id = %s
            """,
            (employee_id,),
        )

        (
            current_role_id,
            is_active,
            updated_at,
        ) = cur.fetchone()

        assert current_role_id == new_role_id
        assert is_active is True
        assert updated_at == event_datetime

        cur.execute(
            """
            SELECT
                role_id,
                annual_salary,
                weekly_hours,
                start_date,
                end_date
            FROM employment_contracts
            WHERE employee_id = %s
            ORDER BY contract_id
            """,
            (employee_id,),
        )

        contracts = cur.fetchall()

        assert len(contracts) == 2

        old_contract = contracts[0]
        new_contract = contracts[1]

        assert old_contract[0] == old_role_id
        assert old_contract[4] == event_datetime.date()

        assert new_contract[0] == new_role_id
        assert float(new_contract[1]) == 42_000.00
        assert float(new_contract[2]) == 40.0
        assert new_contract[3] == event_datetime.date()
        assert new_contract[4] is None

def test_employee_turnover_preserves_headcount(
    db_connection,
    next_simulation_month,
):
    """
    Employee turnover replaces every departure while preserving
    total active headcount.
    """

    event_datetime = (
        next_simulation_month
        + timedelta(hours=10)
    )

    rng = random.Random(42)

    fake = Faker("en_US")
    fake.seed_instance(42)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM employees
            WHERE is_active = true
            """
        )

        headcount_before = cur.fetchone()[0]

    metrics = simulate_employee_turnover(
        conn=db_connection,
        rng=rng,
        fake=fake,
        event_datetime=event_datetime,
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM employees
            WHERE is_active = true
            """
        )

        headcount_after = cur.fetchone()[0]

    assert headcount_after == headcount_before

    assert (
        metrics["external_hires"]
        == metrics["departures"]
    )

    assert metrics["internal_promotions"] >= 0

def test_employee_changes_preserve_replacements_and_apply_growth(
    db_connection,
    next_simulation_month,
):
    """
    Full employee lifecycle preserves replacement headcount
    and adds workforce growth hires.
    """

    event_datetime = (
        next_simulation_month
        + timedelta(hours=10)
    )

    rng = random.Random(42)

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM employees
            WHERE is_active = true
            """
        )

        headcount_before = cur.fetchone()[0]

    metrics = simulate_employee_changes(
        conn=db_connection,
        rng=rng,
        scale="small",
        event_datetime=event_datetime,
    )

    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM employees
            WHERE is_active = true
            """
        )

        headcount_after = cur.fetchone()[0]

    assert (
        metrics["replacement_hires"]
        == metrics["departures"]
    )

    assert (
        headcount_after
        == headcount_before + metrics["growth_hires"]
    )

    assert metrics["internal_promotions"] >= 0
    assert metrics["growth_hires"] >= 0

def test_workforce_growth_creates_occasional_hires(
    db_connection,
    next_simulation_month,
):
    """
    Workforce growth should produce hires over repeated monthly
    events even when expected growth per store is below one.
    """

    rng = random.Random(42)

    fake = Faker("en_US")
    fake.seed_instance(42)

    total_growth_hires = 0

    for month_offset in range(24):
        event_datetime = (
            next_simulation_month
            + timedelta(days=31 * month_offset)
            + timedelta(hours=10)
        )

        total_growth_hires += simulate_workforce_growth(
            conn=db_connection,
            rng=rng,
            fake=fake,
            scale="small",
            event_datetime=event_datetime,
        )

    assert total_growth_hires > 0
