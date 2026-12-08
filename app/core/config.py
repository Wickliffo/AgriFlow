# Batch 2 — central configuration for local, AWS, and Azure deployments

from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AgriFlow"
    app_env: str = "development"
    log_level: str = "INFO"

    # Local PostgreSQL configuration.
    database_url: str = "postgresql+psycopg://agriflow:agriflow@localhost:5432/agriflow"

    # AWS RDS / Azure PostgreSQL connection components.
    db_host: str | None = None
    db_port: int = 5432
    db_name: str = "agriflow"
    db_user: str = "agriflow"
    db_password: str | None = Field(default=None, repr=False)

    payment_provider: str = "simulated"

    # Queue backend selection.
    queue_backend: Literal["local", "sqs", "servicebus"] = "local"

    # AWS SQS.
    sqs_queue_url: str | None = None
    aws_region: str = "af-south-1"

    # Azure Service Bus.
    servicebus_fully_qualified_namespace: str | None = None
    servicebus_queue_name: str | None = None

    @model_validator(mode="after")
    def build_database_url_for_cloud(self):
        if self.db_host:
            if not self.db_password:
                raise ValueError("DB_PASSWORD is required when DB_HOST is configured")

            username = quote_plus(self.db_user)
            password = quote_plus(self.db_password)
            database = quote_plus(self.db_name)

            self.database_url = (
                f"postgresql+psycopg://{username}:{password}"
                f"@{self.db_host}:{self.db_port}/{database}"
            )

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
