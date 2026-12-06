"""
Application configuration loaded from environment variables.
Defaults to a local SQLite database (adaptive_learning.db) so the prototype
runs immediately without external database installation.
"""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve repository root: backend/app/config.py -> cap205/
ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env"
DEFAULT_SQLITE_PATH = ROOT_DIR / "adaptive_learning.db"


class Settings(BaseSettings):
    """Centralized application settings."""

    app_name: str = "Adaptive Learning System"
    app_env: str = "development"
    debug: bool = True
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # Default to SQLite in the project root
    database_url: str | None = None

    # JWT & Cookie settings
    jwt_secret_key: str = "dev_only_change_me_to_a_random_32_byte_secret_key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cookie_secure: bool = False

    # CORS
    allowed_origins: str = "http://127.0.0.1:8000,http://localhost:8000"

    # Development seed passwords (only used by app.seed)
    demo_student_password: str = "Student@123"
    demo_teacher_password: str = "Teacher@123"
    demo_admin_password: str = "Admin@123"

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return explicit DATABASE_URL or default local SQLite file URL."""
        if self.database_url:
            return self.database_url
        return f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
