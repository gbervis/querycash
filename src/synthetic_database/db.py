import keyring
import psycopg

from synthetic_database.config import (
    DB_HOST,
    DB_PORT,
    DB_NAME,
)


SERVICE_NAME = "synthetic-database"


def get_connection(user: str) -> psycopg.Connection:
    password = keyring.get_password(
        SERVICE_NAME,
        user,
    )

    if password is None:
        raise RuntimeError(
            f"No password found in keyring for database user '{user}'"
        )

    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=user,
        password=password,
    )