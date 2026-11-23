import secrets
from getpass import getpass
from pathlib import Path

import keyring
from dotenv import set_key


SERVICE_NAME = "synthetic-database"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"

GENERATED_USERS = [
    "admin01",
    "admin02",
    "admin03",
    "business_app",
    "customer_web",
    "test_runner",
]

RESERVED_USERS = {
    "postgres",
    *GENERATED_USERS,
}


def prompt_password(prompt: str, confirmation_prompt: str) -> str:
    while True:
        password = getpass(prompt)
        confirmation = getpass(confirmation_prompt)

        if password == confirmation:
            return password

        print("Passwords do not match. Please try again.")


def generate_password() -> str:
    return secrets.token_urlsafe(32)


def prompt_username() -> str:
    while True:
        username = input("Choose your database username: ").strip()

        if not username:
            print("Username cannot be empty.")
            continue

        if username.lower() in RESERVED_USERS:
            print(f"'{username}' is a reserved username. Please choose another one.")
            continue

        return username


def generate_technical_credentials() -> dict[str, str]:
    return {
        username: generate_password()
        for username in GENERATED_USERS
    }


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

    for username, password in technical_credentials.items():
        keyring.set_password(
            SERVICE_NAME,
            username,
            password,
        )


def main() -> None:
    postgres_password = getpass("PostgreSQL admin password: ")

    human_username = prompt_username()

    human_password = prompt_password(
        "Choose your password: ",
        "Repeat your password: ",
    )

    technical_credentials = generate_technical_credentials()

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
