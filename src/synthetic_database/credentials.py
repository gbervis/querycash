import secrets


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


def generate_password() -> str:
    """Generate a secure random password."""
    return secrets.token_urlsafe(32)


def generate_technical_credentials() -> dict[str, str]:
    """Generate credentials for all technical database users."""
    return {
        username: generate_password()
        for username in GENERATED_USERS
    }
