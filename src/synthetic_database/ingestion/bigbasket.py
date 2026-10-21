from pathlib import Path
from synthetic_database.initialization import InitializationContext

import pandas as pd
import psycopg

from synthetic_database.simulation_config import SimulationConfig


PROJECT_ROOT = Path(__file__).resolve().parents[3]
BIGBASKET_PATH = PROJECT_ROOT / "data" / "raw" / "BigBasket.csv"


def load_brands(
    conn: psycopg.Connection,
    context: InitializationContext,
) -> dict[str, int]:
    df = pd.read_csv(
        BIGBASKET_PATH,
        usecols=["Brand"],
    )

    brands = sorted(df["Brand"].unique())

    brand_ids = {}

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        for brand_name in brands:
            created_at = context.advance()

            cur.execute(
                """
                INSERT INTO brands (
                    brand_name,
                    created_at,
                    created_by
                )
                VALUES (%s, %s, %s)
                RETURNING brand_id
                """,
                (
                    brand_name,
                    created_at,
                    created_by,
                ),
            )

            brand_id = cur.fetchone()[0]
            brand_ids[brand_name] = brand_id

    return brand_ids

def load_categories(
    conn: psycopg.Connection,
    context: InitializationContext,
) -> dict[str, int]:
    df = pd.read_csv(
        BIGBASKET_PATH,
        usecols=["Category"],
    )

    categories = sorted(df["Category"].unique())

    category_ids = {}

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        for category_name in categories:
            created_at = context.advance()

            cur.execute(
                """
                INSERT INTO categories (
                    category_name,
                    created_at,
                    created_by
                )
                VALUES (%s, %s, %s)
                RETURNING category_id
                """,
                (
                    category_name,
                    created_at,
                    created_by,
                ),
            )

            category_id = cur.fetchone()[0]
            category_ids[category_name] = category_id

    return category_ids