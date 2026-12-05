from functools import lru_cache
import os
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "BondX"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://bondx:bondx_dev_password@localhost:5432/bondx"
    api_v1_prefix: str = "/api/v1"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if not value or (isinstance(value, str) and not value.strip()):
            return "sqlite:///./bondx_eval.db"
        if isinstance(value, str):
            val = value.strip()
            # Render web containers never host Postgres on localhost/127.0.0.1; fall back safely if .env.example was pasted
            if os.getenv("RENDER") == "true" and ("@localhost:" in val or "@127.0.0.1:" in val):
                return "sqlite:///./bondx_eval.db"
            if val.startswith("postgres://"):
                return "postgresql+psycopg://" + val[len("postgres://"):]
            if val.startswith("postgresql://"):
                return "postgresql+psycopg://" + val[len("postgresql://"):]
            return val
        return value
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    rate_limit_requests_per_minute: int = 1200
    max_csv_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    max_csv_rows: int = 25000
    default_output_precision: int = 6

    secret_key: str = "bondx-dev-secret-key-change-in-production-2026"
    access_token_expire_minutes: int = 480

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
