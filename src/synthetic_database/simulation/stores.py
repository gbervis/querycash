from datetime import date, datetime

import psycopg
from faker import Faker

from synthetic_database.generators.employees import STAFFING
from synthetic_database.generators.stores import STORES
from synthetic_database.simulation.employees import hire_external_employee
from synthetic_database.generators.inventory import (
    ASSORTMENT_RATIO,
    REORDER_LEVEL_RANGE,
    STOCK_RANGE,
    generate_aisle_location,
)

def initialize_store_workforce(
    conn: psycopg.Connection,
    rng,
    store_id: int,
    store_format: str,
    event_datetime: datetime,
) -> int:
    """Hire the initial workforce required for a newly opened store."""

    fake = Faker("en_US")
    fake.seed_instance(rng.randint(0, 2**32 - 1))

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT role_id, role_name
            FROM employee_roles
            ORDER BY role_id
            """
        )
        role_ids = {
            role_name: role_id
            for role_id, role_name in cur.fetchall()
        }

    hires = 0

    for role_name, employee_count in STAFFING[store_format].items():
        for _ in range(employee_count):
            hire_external_employee(
                conn=conn,
                rng=rng,
                fake=fake,
                store_id=store_id,
                role_id=role_ids[role_name],
                role_name=role_name,
                event_datetime=event_datetime,
            )

            hires += 1

    return hires


def simulate_store_openings(
    conn: psycopg.Connection,
    rng,
    simulation_date: date,
) -> int:
    """Create stores scheduled to open on the simulation date."""

    stores_to_open = [
        store
        for store in STORES
        if store["opening_date"] == simulation_date
    ]

    if not stores_to_open:
        return 0

    event_datetime = datetime.combine(
        simulation_date,
        datetime.min.time(),
    )

    with conn.cursor() as cur:
        for store in stores_to_open:
            cur.execute(
                """
                SELECT create_store(
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::varchar,
                    %s::date,
                    %s::timestamp
                )
                """,
                (
                    store["store_name"],
                    store["address"],
                    store["city"],
                    store["postal_code"],
                    store["store_format"],
                    store["opening_date"],
                    event_datetime,
                ),
            )

            store_id = cur.fetchone()[0]

            initialize_store_workforce(
                conn=conn,
                rng=rng,
                store_id=store_id,
                store_format=store["store_format"],
                event_datetime=event_datetime,
            )

            initialize_store_inventory(
                conn=conn,
                rng=rng,
                store_id=store_id,
                store_format=store["store_format"],
                event_datetime=event_datetime,
            )

    return len(stores_to_open)

def initialize_store_inventory(
    conn: psycopg.Connection,
    rng,
    store_id: int,
    store_format: str,
    event_datetime: datetime,
) -> int:
    """Generate the initial inventory for a newly opened store."""

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT product_id
            FROM products
            WHERE is_active = true
            ORDER BY product_id
            """
        )

        product_ids = [
            row[0]
            for row in cur.fetchall()
        ]

        if not product_ids:
            raise ValueError(
                "Cannot generate inventory without products."
            )

        assortment_size = round(
            len(product_ids)
            * ASSORTMENT_RATIO[store_format]
        )

        store_products = rng.sample(
            product_ids,
            assortment_size,
        )

        minimum_stock, maximum_stock = (
            STOCK_RANGE[store_format]
        )

        (
            minimum_reorder_level,
            maximum_reorder_level,
        ) = REORDER_LEVEL_RANGE[store_format]

        for product_id in store_products:
            stock_on_hand = rng.randint(
                minimum_stock,
                maximum_stock,
            )

            reorder_level = rng.randint(
                minimum_reorder_level,
                maximum_reorder_level,
            )

            aisle_location = generate_aisle_location(
                rng,
                store_format,
            )

            cur.execute(
                """
                INSERT INTO inventory (
                    store_id,
                    product_id,
                    stock_on_hand,
                    last_restock_date,
                    aisle_location,
                    reorder_level,
                    updated_at
                )
                VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s
                )
                """,
                (
                    store_id,
                    product_id,
                    stock_on_hand,
                    None,
                    aisle_location,
                    reorder_level,
                    event_datetime,
                ),
            )

    return len(store_products)
