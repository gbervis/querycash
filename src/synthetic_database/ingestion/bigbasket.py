from datetime import datetime

import os
from pathlib import Path

import pandas as pd
import psycopg

from synthetic_database.initialization import InitializationContext
from synthetic_database.simulation_config import SimulationConfig


PROJECT_ROOT = Path(__file__).resolve().parents[3]

BIGBASKET_PATH = Path(
    os.getenv(
        "QUERYCASH_BIGBASKET_FILE",
        PROJECT_ROOT / "data" / "raw" / "BigBasket.csv",
    )
)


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

def generate_ean13(product_number: int) -> str:
    body = f"20{product_number:010d}"

    if len(body) != 12:
        raise ValueError(
            f"Cannot generate EAN-13 from product number {product_number}"
        )

    digits = [int(digit) for digit in body]

    checksum = (
        10
        - (
            sum(digits[::2])
            + 3 * sum(digits[1::2])
        )
        % 10
    ) % 10

    return f"{body}{checksum}"
    
def load_products(
    conn: psycopg.Connection,
    context: InitializationContext,
    brand_ids: dict[str, int],
    category_ids: dict[str, int],
) -> dict[str, int]:
    df = pd.read_csv(
        BIGBASKET_PATH,
        usecols=[
            "ProductName",
            "Brand",
            "Category",
            "Quantity",
            "Absolute_Url",
        ],
    )

    df["bigbasket_product_id"] = (
        df["Absolute_Url"]
        .str.extract(r"/pd/(\d+)/", expand=False)
    )

    product_ids = {}

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        for row in df.itertuples(index=False):
            created_at = context.advance()

            cur.execute(
                """
                INSERT INTO products (
                    product_name,
                    brand_id,
                    category_id,
                    barcode,
                    package_size,
                    is_active,
                    created_at,
                    created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING product_id
                """,
                (
                    row.ProductName,
                    brand_ids[row.Brand],
                    category_ids[row.Category],
                    generate_ean13(
                        int(row.bigbasket_product_id)
                    ),
                    row.Quantity,
                    True,
                    created_at,
                    created_by,
                ),
            )

            product_id = cur.fetchone()[0]

            product_ids[row.bigbasket_product_id] = product_id

    return product_ids

def load_product_prices(
    conn: psycopg.Connection,
    context: InitializationContext,
    simulation_start: datetime,
    product_ids: dict[str, int],
) -> int:
    df = pd.read_csv(
        BIGBASKET_PATH,
        usecols=[
            "Price",
            "Absolute_Url",
        ],
    )

    df["bigbasket_product_id"] = (
        df["Absolute_Url"]
        .str.extract(r"/pd/(\d+)/", expand=False)
    )

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        for row in df.itertuples(index=False):
            created_at = context.advance()
            
            cur.execute(
                """
                INSERT INTO product_prices (
                    product_id,
                    price,
                    valid_from,
                    valid_to,
                    created_at,
                    created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    product_ids[row.bigbasket_product_id],
                    row.Price,
                    simulation_start,
                    None,
                    created_at,
                    created_by,
                ),
            )

    return len(df)
