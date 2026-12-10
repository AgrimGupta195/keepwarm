from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "postgresql+asyncpg://keepwarm:keepwarm@localhost:5432/keepwarm"

    # Auth (Simple JWT + optional legacy Clerk)
    jwt_secret: str = "dev-change-this-jwt-secret-in-production"
    jwt_expire_minutes: int = 10080  # 7 days
    clerk_jwks_url: str = "https://example.clerk.accounts.dev/.well-known/jwks.json"
    clerk_allowed_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    clerk_webhook_secret: str = ""

    # Security
    fernet_key: str = ""
    fernet_old_keys: Annotated[list[str], NoDecode] = []
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]

    # Notifications
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""
    email_api_key: str = ""
    email_from: str = "alerts@keepwarm.example.com"
    email_provider: str = "smtp"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True

    # Observability
    sentry_dsn: str = ""
    app_base_url: str = "http://localhost:8000"
    environment: str = "development"
    log_level: str = "INFO"

    # Worker & Checker limits
    run_in_process_workers: bool = False
    max_concurrent_checks: int = 50
    worker_batch_size: int = 100
    worker_poll_interval_seconds: float = 1.0
    notifier_batch_size: int = 50
    notifier_poll_interval_seconds: float = 2.0
    global_request_timeout_seconds: int = 60
    max_response_bytes: int = 65536
    max_redirects: int = 3
    user_agent: str = "KeepWarm/1.0 (+https://keepwarm.example.com/bot; abuse@keepwarm.example.com)"

    # Plan & Abuse limits
    max_monitors_per_user: int = 20
    min_interval_seconds: int = 60
    max_custom_headers_bytes: int = 4096
    per_host_rate_cap: int = 10

    @field_validator("clerk_allowed_origins", "fernet_old_keys", "cors_origins", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> list[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        if isinstance(v, list):
            return [str(item).strip() for item in v if str(item).strip()]
        return []


@lru_cache
def get_settings() -> Settings:
    return Settings()
