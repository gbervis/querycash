"""Synthetic procurement activity generation.

The procurement simulation identifies products that require replenishment,
calculates the quantity to order, groups requirements by store and supplier,
and creates purchase orders through the PostgreSQL transactional function.

Python decides what needs to be ordered and how much, while PostgreSQL
validates and executes the purchase order transaction.
"""

from collections import defaultdict
from datetime import date, timedelta
import random

import psycopg
from psycopg.types.json import Jsonb


TARGET_STOCK_MULTIPLIER = 5

MIN_DELIVERY_DAYS = 1
MAX_DELIVERY_DAYS = 5


def find_reorder_requirements(
    conn: psycopg.Connection,
    order_date: date,
) -> list[dict]:
    """
    Find inventory items requiring replenishment.

    Stock already included in open purchase orders is considered when
    determining whether additional inventory needs to be ordered.
    """

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                i.store_id,
                i.product_id,
                i.stock_on_hand,
                i.reorder_level,
                ps.supplier_id,
                COALESCE(
                    SUM(poi.quantity),
                    0
                ) AS stock_on_order
            FROM inventory AS i
            JOIN stores AS s
                ON s.store_id = i.store_id
            JOIN products AS p
                ON p.product_id = i.product_id
            JOIN product_suppliers AS ps
                ON ps.product_id = i.product_id
            JOIN suppliers AS sup
                ON sup.supplier_id = ps.supplier_id
            LEFT JOIN purchase_orders AS po
                ON po.store_id = i.store_id
                AND po.supplier_id = ps.supplier_id
                AND po.status = 'OPEN'
            LEFT JOIN purchase_order_items AS poi
                ON poi.purchase_order_id = po.purchase_order_id
                AND poi.product_id = i.product_id
            WHERE i.reorder_level > 0
              AND s.is_active = true
              AND p.is_active = true
              AND sup.is_active = true
              AND ps.valid_from <= %s
              AND (
                  ps.valid_to IS NULL
                  OR ps.valid_to > %s
              )
            GROUP BY
                i.store_id,
                i.product_id,
                i.stock_on_hand,
                i.reorder_level,
                ps.supplier_id
            HAVING
                i.stock_on_hand
                + COALESCE(SUM(poi.quantity), 0)
                <= i.reorder_level
            ORDER BY
                i.store_id,
                ps.supplier_id,
                i.product_id;
            """,
            (
                order_date,
                order_date,
            ),
        )

        rows = cursor.fetchall()

    requirements = []

    for (
        store_id,
        product_id,
        stock_on_hand,
        reorder_level,
        supplier_id,
        stock_on_order,
    ) in rows:
        target_stock = (
            reorder_level * TARGET_STOCK_MULTIPLIER
        )

        order_quantity = (
            target_stock
            - stock_on_hand
            - stock_on_order
        )

        requirements.append(
            {
                "store_id": store_id,
                "supplier_id": supplier_id,
                "product_id": product_id,
                "quantity": int(order_quantity),
            }
        )

    return requirements


def group_reorder_requirements(
    requirements: list[dict],
) -> dict[tuple[int, int], list[dict]]:
    """
    Group reorder requirements by store and supplier.
    """

    grouped_requirements = defaultdict(list)

    for requirement in requirements:
        key = (
            requirement["store_id"],
            requirement["supplier_id"],
        )

        grouped_requirements[key].append(
            {
                "product_id": requirement["product_id"],
                "quantity": requirement["quantity"],
            }
        )

    return dict(grouped_requirements)


def create_purchase_orders(
    conn: psycopg.Connection,
    order_date: date,
    rng: random.Random,
) -> list[int]:
    """
    Create purchase orders for all products requiring replenishment.
    """

    requirements = find_reorder_requirements(
        conn,
        order_date,
    )

    grouped_requirements = group_reorder_requirements(
        requirements
    )

    purchase_order_ids = []

    with conn.cursor() as cursor:
        for (
            store_id,
            supplier_id,
        ), items in grouped_requirements.items():

            delivery_days = rng.randint(
                MIN_DELIVERY_DAYS,
                MAX_DELIVERY_DAYS,
            )

            expected_delivery_date = (
                order_date
                + timedelta(days=delivery_days)
            )

            cursor.execute(
                """
                SELECT create_purchase_order(
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                );
                """,
                (
                    supplier_id,
                    store_id,
                    order_date,
                    expected_delivery_date,
                    Jsonb(items),
                ),
            )

            purchase_order_id = cursor.fetchone()[0]

            purchase_order_ids.append(
                purchase_order_id
            )

    return purchase_order_ids
