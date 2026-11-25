import os
from pathlib import Path

from synthetic_database.credentials import (
    generate_technical_credentials,
)


CREDENTIALS_DIR = Path(
    os.getenv(
        "QUERYCASH_CREDENTIALS_DIR",
        "/run/querycash",
    )
)

CREDENTIALS_FILE = (
    CREDENTIALS_DIR / "technical_credentials.env"
)


def write_credentials(
    credentials: dict[str, str],
) -> None:
    CREDENTIALS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    lines = [
        f"DB_PASSWORD_{username.upper()}={password}"
        for username, password in credentials.items()
    ]

    CREDENTIALS_FILE.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    if CREDENTIALS_FILE.exists():
        print(
            "Docker technical credentials already exist. "
            "Existing credentials were preserved."
        )
        return

    credentials = generate_technical_credentials()

    write_credentials(credentials)

    print(
        "Docker technical credentials generated successfully."
    )


if __name__ == "__main__":
    main()
