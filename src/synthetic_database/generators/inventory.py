import psycopg

from synthetic_database.initialization import InitializationContext


ASSORTMENT_RATIO = {
    "Convenience": 0.30,
    "Medium Supermarket": 0.60,
    "Large Supermarket": 0.85,
}


STOCK_RANGE = {
    "Convenience": (5, 30),
    "Medium Supermarket": (10, 60),
    "Large Supermarket": (15, 100),
}


REORDER_LEVEL_RANGE = {
    "Convenience": (5, 10),
    "Medium Supermarket": (10, 20),
    "Large Supermarket": (15, 30),
}


AISLE_COUNT = {
    "Convenience": 8,
    "Medium Supermarket": 15,
    "Large Supermarket": 25,
}


INVENTORY_BATCH_SIZE = 5_000


def generate_aisle_location(
    context: InitializationContext,
    store_format: str,
) -> str:
    """Generate a synthetic aisle location for a product."""

    aisle_number = context.rng.randint(
        1,
        AISLE_COUNT[store_format],
    )

    return f"A{aisle_number:02d}"


def load_initial_inventory(
    conn: psycopg.Connection,
    context: InitializationContext,
    store_ids: dict[str, int],
) -> int:
    """
    Generate the inventory state existing at simulation start.

    Each store carries a subset of the active product catalog
    according to its store format.

    Inventory is treated as an initial bulk-loaded snapshot.
    Rows are timestamped in batches rather than as individual
    simulated business events.
    """

    with conn.cursor() as cur:

        cur.execute(
            """
            SELECT
                product_id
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

        cur.execute(
            """
            SELECT
                store_id,
                store_format
            FROM stores
            WHERE store_id = ANY(%s)
              AND is_active = true
            ORDER BY store_id
            """,
            (list(store_ids.values()),),
        )

        stores = cur.fetchall()

        inventory_count = 0

        # Initial timestamp for the bulk load.
        batch_updated_at = context.advance()

        for store_id, store_format in stores:

            assortment_ratio = (
                ASSORTMENT_RATIO[store_format]
            )

            assortment_size = round(
                len(product_ids) * assortment_ratio
            )

            store_products = context.rng.sample(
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

                # Advance the simulated load timestamp
                # every 5,000 inventory rows.
                if (
                    inventory_count > 0
                    and inventory_count % INVENTORY_BATCH_SIZE == 0
                ):
                    batch_updated_at = context.advance()

                stock_on_hand = context.rng.randint(
                    minimum_stock,
                    maximum_stock,
                )

                reorder_level = context.rng.randint(
                    minimum_reorder_level,
                    maximum_reorder_level,
                )

                aisle_location = generate_aisle_location(
                    context,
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
                        batch_updated_at,
                    ),
                )

                inventory_count += 1

    return inventory_count