"""Application settings loaded from environment variables / .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Typed application configuration."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/event_booking_db"
    test_database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/event_booking_test_db"

    jwt_secret_key: str = "dev-secret-key-change-me-at-least-32-bytes"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    otp_expire_minutes: int = 10
    otp_max_attempts: int = 5

    email_backend: str = "console"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = "noreply@eventkata.local"

    admin_email: str = "admin@eventkata.local"
    admin_password: str = "AdminPassword123!"
    admin_name: str = "System Admin"

    cors_origins: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
