# Batch 2 — configuration and environment loading
from functools import lru_cache

from pydantic import Field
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
    database_url: str = Field(
        default="postgresql+psycopg://agriflow:agriflow@localhost:5432/agriflow"
    )
    payment_provider: str = "simulated"
    queue_backend: str = "local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
