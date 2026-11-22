# main()
#  │
#  ├── get postgres password
#  │
#  ├── connect → postgres
#  │      ├── roles
#  │      ├── memberships
#  │      └── create database
#  │
#  │   connection closes
#  │
#  └── connect → querycash
#         │
#         ├── SET ROLE synthetic_owner
#         └── execute 01_tables.sql

import os
from pathlib import Path

import keyring
import psycopg
from dotenv import load_dotenv
from psycopg import sql


SERVICE_NAME = "synthetic-database"

GROUP_ROLES = [
    "synthetic_owner",
    "synthetic_admin",
    "synthetic_business",
    "synthetic_web",
    "synthetic_auditor",
    "synthetic_test",
]

LOGIN_ROLES = {
    "admin01": "synthetic_admin",
    "admin02": "synthetic_admin",
    "admin03": "synthetic_admin",
    "business_app": "synthetic_business",
    "customer_web": "synthetic_web",
    "test_runner": "synthetic_test",
}

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILES = [
    PROJECT_ROOT / "sql" / "schema" / "01_tables.sql",
    PROJECT_ROOT / "sql" / "schema" / "02_constraints.sql",
    PROJECT_ROOT / "sql" / "schema" / "03_indexes.sql",
]

PERMISSION_FILES = [
    PROJECT_ROOT / "sql" / "setup" / "01_permissions.sql",
]

FUNCTION_FILES = [
    PROJECT_ROOT / "sql" / "functions" / "record_sale.sql",
    PROJECT_ROOT / "sql" / "functions" / "create_purchase_order.sql",
    PROJECT_ROOT / "sql" / "functions" / "receive_goods.sql",
    PROJECT_ROOT / "sql" / "functions" / "record_return.sql",
    PROJECT_ROOT / "sql" / "functions" / "change_supplier_cost.sql",
    PROJECT_ROOT / "sql" / "functions" / "change_product_price.sql",
    PROJECT_ROOT / "sql" / "functions" / "register_customer.sql",
    PROJECT_ROOT / "sql" / "functions" / "deactivate_customer.sql",
    PROJECT_ROOT / "sql" / "functions" / "change_loyalty_tier.sql",
    PROJECT_ROOT / "sql" / "functions" / "terminate_employee.sql",
    PROJECT_ROOT / "sql" / "functions" / "hire_employee.sql",
    PROJECT_ROOT / "sql" / "functions" / "promote_employee.sql",
    PROJECT_ROOT / "sql" / "functions" / "create_store.sql",
    PROJECT_ROOT / "sql" / "functions" / "create_store_inventory_item.sql",
    PROJECT_ROOT / "sql" / "functions" / "create_simulation_run.sql",
    PROJECT_ROOT / "sql" / "functions" / "update_simulation_checkpoint.sql",
    PROJECT_ROOT / "sql" / "functions" / "complete_simulation_run.sql",
    PROJECT_ROOT / "sql" / "functions" / "fail_simulation_run.sql",
    PROJECT_ROOT / "sql" / "functions" / "fail_abandoned_simulation_runs.sql",
]

load_dotenv()

DB_HOST = os.environ["DB_HOST"]
DB_PORT = int(os.environ["DB_PORT"])
DB_NAME = os.environ["DB_NAME"]
HUMAN_USER = os.environ["DB_HUMAN_USER"]


def role_exists(connection, role_name: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s",
            (role_name,),
        )
        return cursor.fetchone() is not None


def create_group_role(connection, role_name: str) -> None:
    with connection.cursor() as cursor:
        if not role_exists(connection, role_name):
            cursor.execute(
                sql.SQL("CREATE ROLE {} NOLOGIN").format(
                    sql.Identifier(role_name)
                )
            )
            print(f"Created role '{role_name}'.")
        else:
            cursor.execute(
                sql.SQL("ALTER ROLE {} NOLOGIN").format(
                    sql.Identifier(role_name)
                )
            )
            print(f"Role '{role_name}' already exists.")


def create_login_role(
    connection,
    role_name: str,
    password: str,
    member_of: str,
) -> None:
    with connection.cursor() as cursor:
        if not role_exists(connection, role_name):
            cursor.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(role_name),
                    sql.Literal(password),
                )
            )
            print(f"Created login role '{role_name}'.")
        else:
            print(f"Role '{role_name}' already exists.")

        cursor.execute(
            sql.SQL("GRANT {} TO {}").format(
                sql.Identifier(member_of),
                sql.Identifier(role_name),
            )
        )


def database_exists(connection, database_name: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (database_name,),
        )
        return cursor.fetchone() is not None


def create_database(connection, database_name: str) -> None:
    if database_exists(connection, database_name):
        print(f"Database '{database_name}' already exists.")
        return

    with connection.cursor() as cursor:
        cursor.execute(
            sql.SQL("CREATE DATABASE {} OWNER {}").format(
                sql.Identifier(database_name),
                sql.Identifier("synthetic_owner"),
            )
        )

    print(f"Created database '{database_name}'.")
    return True


def execute_sql_file(
    connection,
    file_path: Path,
) -> None:
    sql_script = file_path.read_text(encoding="utf-8")

    with connection.cursor() as cursor:
        cursor.execute(
            sql.SQL("SET ROLE {}").format(
                sql.Identifier("synthetic_owner")
            )
        )

        cursor.execute(sql_script)

        cursor.execute("RESET ROLE")

    print(f"Executed '{file_path.name}'.")


def main() -> None:
    postgres_password = keyring.get_password(
        SERVICE_NAME,
        "postgres",
    )

    if postgres_password is None:
        raise RuntimeError(
            "PostgreSQL admin password was not found in keyring."
        )

    human_password = keyring.get_password(
        SERVICE_NAME,
        HUMAN_USER,
    )

    if human_password is None:
        raise RuntimeError(
            f"Password for '{HUMAN_USER}' was not found in keyring."
        )

    # Bootstrap PostgreSQL roles and database
    with psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname="postgres",
        user="postgres",
        password=postgres_password,
        autocommit=True,
    ) as connection:

        for role_name in GROUP_ROLES:
            create_group_role(connection, role_name)

        for role_name, member_of in LOGIN_ROLES.items():
            password = keyring.get_password(
                SERVICE_NAME,
                role_name,
            )

            if password is None:
                raise RuntimeError(
                    f"Password for '{role_name}' was not found in keyring."
                )

            create_login_role(
                connection,
                role_name,
                password,
                member_of,
            )

        create_login_role(
            connection,
            HUMAN_USER,
            human_password,
            "synthetic_auditor",
        )

        database_created = create_database(connection, DB_NAME)

    if database_created:
        with psycopg.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user="postgres",
            password=postgres_password,
        ) as connection:
            for file_path in SCHEMA_FILES:
                execute_sql_file(connection, file_path)
    
            for file_path in FUNCTION_FILES:
                execute_sql_file(connection, file_path)
    
            for file_path in PERMISSION_FILES:
                execute_sql_file(connection, file_path)
    else:
        print(
            f"Database '{DB_NAME}' is already initialized. "
            "Existing data was preserved."
        )



if __name__ == "__main__":
    main()
