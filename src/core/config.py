from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from pydantic import EmailStr, AnyUrl
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Literal


class Settings(BaseSettings):
    """
    This class defines Pydantic validation for the env variables that used in
    rest of the project.
    This will assure the used enviroment variables are properly defined
    and have proper values.
    """

    # Basic App Config
    PROJECT_NAME: str = "Team Task Manager API"
    VERSION: str = "1.0.0"
    DESCRIPTION: str = "API for managing team tasks and notifications"
    ENVIRONMENT: Literal["development", "staging", "production"] = "staging"
    DEBUG: bool = False

    # CORS Configuration
    BACKEND_CORS_ORIGINS: List[str] = []

    # Database & Redis - AnyUrl enforces pattern validation at startup time
    DATABASE_URL: AnyUrl
    REDIS_URL: AnyUrl

    # Config for health check of API
    REDIS_KEY_HEALTH: str = "api:health_tests"
    HEALTH_TESTS_MAX_AGE: timedelta = timedelta(minutes=15)

    # JWT Authentication
    JWT_SECRET_ACCESS: str
    JWT_SECRET_REFRESH: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Throttling
    AUTH_CONCURRENCY_LIMIT: int = 10
    THROTTLE_TIMEOUT_SECONDS: float = 10.0

    # SMTP
    SMTP_EMAIL: EmailStr
    SMTP_PASSWORD: str
    SMTP_SERVER: str
    SMTP_PORT: int = 587

    # Email Templates
    TASK_TEMPLATE_PATH: Path = Path("src/worker/task-template.html")
    TASK_DIGEST_TEMPLATE_PATH: Path = Path("src/worker/digest-template.html")
    RESET_PASSWORD_TEMPLATE_PATH: Path = Path("src/worker/reset-password-template.html")

    # Logging
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOGGING_PATH: Path = Path("/app/logs")
    LOGGING_FILE_NAME: str = "api_permanent.log"

    # Pydantic Configuration
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# catching the enviroment variables for the future uses
@lru_cache()
def get_settings() -> Settings:
    """
    This function returns the settings object.
    It uses lru_cache to cache the settings object so that it is not created
    more than once.
    """
    return Settings()
