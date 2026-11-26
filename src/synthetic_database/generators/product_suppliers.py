from datetime import datetime

import psycopg

from synthetic_database.initialization import InitializationContext


MIN_CATEGORIES_PER_SUPPLIER = 1
MAX_CATEGORIES_PER_SUPPLIER = 3

MIN_PURCHASE_COST_RATIO = 0.55
MAX_PURCHASE_COST_RATIO = 0.80


def build_supplier_category_map(
    context: InitializationContext,
    supplier_ids: list[int],
    category_ids: list[int],
) -> dict[int, list[int]]:
    """
    Assign suppliers to product categories.

    Each supplier operates in 1 to 3 categories, while ensuring
    that every category has at least one compatible supplier.
    """

    suppliers_by_category = {
        category_id: []
        for category_id in category_ids
    }

    # First guarantee that every category has at least one supplier.
    shuffled_suppliers = supplier_ids.copy()
    context.rng.shuffle(shuffled_suppliers)

    for index, category_id in enumerate(category_ids):
        supplier_id = shuffled_suppliers[
            index % len(shuffled_suppliers)
        ]

        suppliers_by_category[category_id].append(
            supplier_id
        )

    # Then assign each supplier to additional categories.
    for supplier_id in supplier_ids:

        current_categories = [
            category_id
            for category_id, suppliers
            in suppliers_by_category.items()
            if supplier_id in suppliers
        ]

        target_category_count = context.rng.randint(
            MIN_CATEGORIES_PER_SUPPLIER,
            MAX_CATEGORIES_PER_SUPPLIER,
        )

        categories_needed = max(
            0,
            target_category_count - len(current_categories),
        )

        available_categories = [
            category_id
            for category_id in category_ids
            if category_id not in current_categories
        ]

        context.rng.shuffle(available_categories)

        for category_id in available_categories[
            :categories_needed
        ]:
            suppliers_by_category[category_id].append(
                supplier_id
            )

    return suppliers_by_category


def generate_supplier_product_code(
    supplier_id: int,
    sequence_number: int,
) -> str:
    """
    Generate a synthetic product code belonging to a supplier.
    """

    return (
        f"SUP{supplier_id:04d}-"
        f"{sequence_number:06d}"
    )


def load_initial_product_suppliers(
    conn: psycopg.Connection,
    context: InitializationContext,
    simulation_start: datetime,
    supplier_ids: dict[str, int],
) -> int:
    """
    Assign exactly one active supplier to every product
    existing at simulation start.
    """

    supplier_id_list = list(
        supplier_ids.values()
    )

    if not supplier_id_list:
        raise ValueError(
            "Cannot assign products without suppliers."
        )

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        cur.execute(
            """
            SELECT
                category_id
            FROM categories
            ORDER BY category_id
            """
        )

        category_ids = [
            row[0]
            for row in cur.fetchall()
        ]

        if not category_ids:
            raise ValueError(
                "Cannot assign suppliers without categories."
            )

        suppliers_by_category = (
            build_supplier_category_map(
                context,
                supplier_id_list,
                category_ids,
            )
        )

        cur.execute(
            """
            SELECT
                product_id,
                category_id
            FROM products
            WHERE is_active = true
            ORDER BY product_id
            """
        )

        products = cur.fetchall()

        # Counter used to generate supplier-specific product codes.
        supplier_sequences = {
            supplier_id: 0
            for supplier_id in supplier_id_list
        }

        relationship_count = 0

        for product_id, category_id in products:

            compatible_suppliers = (
                suppliers_by_category[category_id]
            )

            supplier_id = context.rng.choice(
                compatible_suppliers
            )

            supplier_sequences[supplier_id] += 1

            supplier_product_code = (
                generate_supplier_product_code(
                    supplier_id,
                    supplier_sequences[supplier_id],
                )
            )

            cur.execute(
                """
                SELECT price
                FROM product_prices
                WHERE product_id = %s
                ORDER BY valid_from DESC
                LIMIT 1
                """,
                (product_id,),
            )

            retail_price = cur.fetchone()[0]

            unit_cost = round(
                float(retail_price)
                * context.rng.uniform(
                    MIN_PURCHASE_COST_RATIO,
                    MAX_PURCHASE_COST_RATIO,
                ),
                2,
            )

            valid_from = simulation_start
            created_at = context.advance()

            cur.execute(
                """
                INSERT INTO product_suppliers (
                    product_id,
                    supplier_id,
                    supplier_product_code,
                    unit_cost,
                    valid_from,
                    valid_to,
                    created_at,
                    created_by
                )
                VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s
                )
                """,
                (
                    product_id,
                    supplier_id,
                    supplier_product_code,
                    unit_cost,
                    valid_from,
                    None,
                    created_at,
                    created_by,
                ),
            )

            relationship_count += 1

    return relationship_count