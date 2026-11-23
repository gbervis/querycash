from getpass import getpass
from pathlib import Path

import keyring
from dotenv import set_key

from synthetic_database.credentials import (
    GENERATED_USERS,
    RESERVED_USERS,
    generate_technical_credentials,
)


SERVICE_NAME = "synthetic-database"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"


def prompt_password(
    prompt: str,
    confirmation_prompt: str,
) -> str:
    while True:
        password = getpass(prompt)
        confirmation = getpass(confirmation_prompt)

        if password == confirmation:
            return password

        print("Passwords do not match. Please try again.")


def prompt_username() -> str:
    while True:
        username = input(
            "Choose your database username: "
        ).strip()

        if not username:
            print("Username cannot be empty.")
            continue

        if username.lower() in RESERVED_USERS:
            print(
                f"'{username}' is a reserved username. "
                "Please choose another one."
            )
            continue

        return username


def store_keyring_credentials(
    postgres_password: str,
    human_username: str,
    human_password: str,
    technical_credentials: dict[str, str],
) -> None:
    keyring.set_password(
        SERVICE_NAME,
        "postgres",
        postgres_password,
    )

    keyring.set_password(
        SERVICE_NAME,
        human_username,
        human_password,
    )

    for username in GENERATED_USERS:
        keyring.set_password(
            SERVICE_NAME,
            username,
            technical_credentials[username],
        )


def main() -> None:
    postgres_password = getpass(
        "PostgreSQL admin password: "
    )

    human_username = prompt_username()

    human_password = prompt_password(
        "Choose your password: ",
        "Repeat your password: ",
    )

    technical_credentials = (
        generate_technical_credentials()
    )

    store_keyring_credentials(
        postgres_password,
        human_username,
        human_password,
        technical_credentials,
    )

    set_key(
        ENV_FILE,
        "DB_HUMAN_USER",
        human_username,
        quote_mode="never",
    )

    print("Credentials stored successfully.")


if __name__ == "__main__":
    main()