import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    staff_email: str
    staff_password: str
    token_minutes: int = 60


def load() -> Settings:
    """Read settings from the environment, and refuse to start with weak or missing secrets."""
    secret, password = os.getenv("SECRET_KEY", ""), os.getenv("STAFF_PASSWORD", "")
    if len(secret) < 32:
        raise RuntimeError("Set SECRET_KEY to at least 32 characters.")
    if len(password) < 10:
        raise RuntimeError("Set STAFF_PASSWORD to at least 10 characters.")
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///shop.db"),
        secret_key=secret,
        staff_email=os.getenv("STAFF_EMAIL", "staff@pebblewick.example"),
        staff_password=password,
    )
