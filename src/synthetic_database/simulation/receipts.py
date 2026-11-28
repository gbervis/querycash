"""Synthetic goods receipt activity generation.

The receipt simulation identifies open purchase orders whose expected
delivery date has been reached and receives all quantities that remain
outstanding.

Python decides which purchase orders should be received, while PostgreSQL
validates and executes each goods receipt transaction.
"""

from datetime import date, datetime, time

import psycopg
from psycopg.types.json import Jsonb

RECEIPT_TIME = time(7, 0)


def find_due_purchase_orders(
    conn: psycopg.Connection,
    receipt_date: date,
) -> list[dict]:
    """
    Find open purchase orders due for delivery.

    Outstanding quantities account for any goods already received.
    """

    with conn.cursor() as cursor:
        cursor.execute(
            """
            WITH received_quantities AS (
                SELECT
                    purchase_order_id,
                    purchase_order_line_number,
                    SUM(quantity) AS quantity_received
                FROM goods_receipt_items
                GROUP BY
                    purchase_order_id,
                    purchase_order_line_number
            )
            SELECT
                po.purchase_order_id,
                poi.line_number,
                poi.quantity
                    - COALESCE(
                        rq.quantity_received,
                        0
                    ) AS quantity_remaining
            FROM purchase_orders AS po
            JOIN purchase_order_items AS poi
                ON poi.purchase_order_id =
                   po.purchase_order_id
            LEFT JOIN received_quantities AS rq
                ON rq.purchase_order_id =
                   poi.purchase_order_id
                AND rq.purchase_order_line_number =
                    poi.line_number
            WHERE po.status = 'OPEN'
              AND po.expected_delivery_date IS NOT NULL
              AND po.expected_delivery_date <= %s
              AND (
                  poi.quantity
                  - COALESCE(
                      rq.quantity_received,
                      0
                  )
              ) > 0
            ORDER BY
                po.purchase_order_id,
                poi.line_number;
            """,
            (receipt_date,),
        )

        rows = cursor.fetchall()

    purchase_orders = {}

    for (
        purchase_order_id,
        line_number,
        quantity_remaining,
    ) in rows:
        if purchase_order_id not in purchase_orders:
            purchase_orders[purchase_order_id] = {
                "purchase_order_id": purchase_order_id,
                "items": [],
            }

        purchase_orders[purchase_order_id][
            "items"
        ].append(
            {
                "line_number": line_number,
                "quantity": int(quantity_remaining),
            }
        )

    return list(purchase_orders.values())


def receive_due_purchase_orders(
    conn: psycopg.Connection,
    receipt_date: date,
) -> list[int]:
    """
    Receive all outstanding quantities for purchase orders due by the
    specified date.
    """

    due_purchase_orders = find_due_purchase_orders(
        conn,
        receipt_date,
    )

    receipt_datetime = datetime.combine(
        receipt_date,
        RECEIPT_TIME,
    )

    goods_receipt_ids = []

    with conn.cursor() as cursor:
        for purchase_order in due_purchase_orders:          
            cursor.execute(
                """
                SELECT receive_goods(
                    %s,
                    %s,
                    %s
                );
                """,
                (
                    purchase_order["purchase_order_id"],
                    receipt_datetime,
                    Jsonb(purchase_order["items"]),
                ),
            )

            goods_receipt_id = cursor.fetchone()[0]

            goods_receipt_ids.append(
                goods_receipt_id
            )

    return goods_receipt_ids
