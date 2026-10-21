from datetime import date

import psycopg

from synthetic_database.initialization import InitializationContext


STORES = [
    {
        "store_name": "QueryCash Manhattan",
        "address": "125 West 28th Street",
        "city": "New York",
        "postal_code": "10001",
        "store_format": "Convenience",
        "opening_date": date(2001, 3, 17),
    },
    {
        "store_name": "QueryCash Chicago Loop",
        "address": "180 North Lake Street",
        "city": "Chicago",
        "postal_code": "60601",
        "store_format": "Medium Supermarket",
        "opening_date": date(2003, 9, 8),
    },
    {
        "store_name": "QueryCash Downtown LA",
        "address": "350 South Spring Street",
        "city": "Los Angeles",
        "postal_code": "90012",
        "store_format": "Large Supermarket",
        "opening_date": date(2005, 5, 21),
    },
    {
        "store_name": "QueryCash Houston Central",
        "address": "815 Walker Street",
        "city": "Houston",
        "postal_code": "77002",
        "store_format": "Large Supermarket",
        "opening_date": date(2008, 11, 3),
    },
    {
        "store_name": "QueryCash Phoenix Central",
        "address": "220 East Van Buren Street",
        "city": "Phoenix",
        "postal_code": "85004",
        "store_format": "Medium Supermarket",
        "opening_date": date(2011, 2, 14),
    },
    {
        "store_name": "QueryCash Philadelphia Center",
        "address": "1700 Market Street",
        "city": "Philadelphia",
        "postal_code": "19103",
        "store_format": "Medium Supermarket",
        "opening_date": date(2013, 8, 26),
    },
    {
        "store_name": "QueryCash San Antonio Central",
        "address": "215 East Commerce Street",
        "city": "San Antonio",
        "postal_code": "78205",
        "store_format": "Large Supermarket",
        "opening_date": date(2016, 4, 11),
    },
    {
        "store_name": "QueryCash San Diego Downtown",
        "address": "625 Broadway",
        "city": "San Diego",
        "postal_code": "92101",
        "store_format": "Convenience",
        "opening_date": date(2018, 7, 19),
    },
    {
        "store_name": "QueryCash Dallas Downtown",
        "address": "1900 Main Street",
        "city": "Dallas",
        "postal_code": "75201",
        "store_format": "Medium Supermarket",
        "opening_date": date(2021, 1, 25),
    },
    {
        "store_name": "QueryCash Seattle Central",
        "address": "1500 Fourth Avenue",
        "city": "Seattle",
        "postal_code": "98101",
        "store_format": "Convenience",
        "opening_date": date(2024, 6, 10),
    },
]


def load_initial_stores(
    conn: psycopg.Connection,
    context: InitializationContext,
    simulation_start: datetime,
) -> dict[str, int]:
    store_ids = {}

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        for store in STORES:
            if store["opening_date"] > context.current_datetime.date():
                continue

            created_at = context.advance()

            cur.execute(
                """
                INSERT INTO stores (
                    store_name,
                    address,
                    city,
                    postal_code,
                    store_format,
                    opening_date,
                    is_active,
                    created_at,
                    created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING store_id
                """,
                (
                    store["store_name"],
                    store["address"],
                    store["city"],
                    store["postal_code"],
                    store["store_format"],
                    store["opening_date"],
                    True,
                    created_at,
                    created_by,
                ),
            )

            store_id = cur.fetchone()[0]
            store_ids[store["store_name"]] = store_id

    return store_ids