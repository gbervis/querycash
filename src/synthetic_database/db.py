import os
from pathlib import Path

import keyring
import psycopg

from synthetic_database.config import (
    DB_HOST,
    DB_PORT,
    DB_NAME,
)


SERVICE_NAME = "synthetic-database"

CREDENTIALS_FILE = Path(
    os.getenv(
        "QUERYCASH_CREDENTIALS_FILE",
        "/run/querycash/technical_credentials.env",
    )
)


def get_file_password(user: str) -> str | None:
    if not CREDENTIALS_FILE.exists():
        return None

    env_variable = f"DB_PASSWORD_{user.upper()}"

    for line in CREDENTIALS_FILE.read_text(
        encoding="utf-8"
    ).splitlines():
        key, separator, value = line.partition("=")

        if separator and key == env_variable:
            return value

    return None


def get_database_password(user: str) -> str:
    env_variable = f"DB_PASSWORD_{user.upper()}"

    password = os.getenv(env_variable)

    if password is not None:
        return password

    password = get_file_password(user)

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
