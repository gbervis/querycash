import os

import keyring
import psycopg

from synthetic_database.config import (
    DB_HOST,
    DB_PORT,
    DB_NAME,
)


SERVICE_NAME = "synthetic-database"


def get_database_password(user: str) -> str:
    env_variable = f"DB_PASSWORD_{user.upper()}"

    password = os.getenv(env_variable)

    if password is not None:
        return password

    password = keyring.get_password(
        SERVICE_NAME,
        user,
    )

    if password is None:
        raise RuntimeError(
            f"No password found for database user '{user}'"
        )

    return password


def get_connection(user: str) -> psycopg.Connection:
    password = get_database_password(user)

    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=user,
        password=password,
    )
