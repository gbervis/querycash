from datetime import datetime

from synthetic_database.initialization import InitializationContext
from synthetic_database.ingestion.bigbasket import load_product_prices
from synthetic_database.generators.product_suppliers import (
    load_initial_product_suppliers,
)

def test_initial_product_prices_start_at_simulation_start(
    db_connection,
    simulation_start_datetime,
):
    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_prices
            WHERE valid_from < %s
            """,
            (simulation_start_datetime,),
        )

        earlier_versions = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_prices
            WHERE valid_from = %s
            """,
            (simulation_start_datetime,),
        )

        initial_versions = cur.fetchone()[0]

    assert earlier_versions == 0
    assert initial_versions > 0


def test_initial_product_suppliers_start_at_simulation_start(
    db_connection,
    simulation_start_datetime,
):
    with db_connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_suppliers
            WHERE valid_from < %s
            """,
            (simulation_start_datetime,),
        )

        earlier_versions = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM product_suppliers
            WHERE valid_from = %s
            """,
            (simulation_start_datetime,),
        )

        initial_versions = cur.fetchone()[0]

    assert earlier_versions == 0
    assert initial_versions > 0
