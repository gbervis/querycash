import psycopg

from synthetic_database.initialization import InitializationContext


EMPLOYEE_ROLES = [
    "Assistant Manager",
    "Cashier",
    "Customer Service",
    "Online Picker",
    "Stock Assistant",
    "Store Manager",
    "Supervisor",
]


def load_employee_roles(
    conn: psycopg.Connection,
    context: InitializationContext,
) -> dict[str, int]:
    role_ids = {}

    with conn.cursor() as cur:
        cur.execute("SELECT current_user")
        created_by = cur.fetchone()[0]

        for role_name in EMPLOYEE_ROLES:
            created_at = context.advance()

            cur.execute(
                """
                INSERT INTO employee_roles (
                    role_name,
                    created_at,
                    created_by
                )
                VALUES (%s, %s, %s)
                RETURNING role_id
                """,
                (
                    role_name,
                    created_at,
                    created_by,
                ),
            )

            role_id = cur.fetchone()[0]
            role_ids[role_name] = role_id

    return role_ids