from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "local"
    database_url: str = "postgresql://taskhub:taskhub@localhost:5432/taskhub"
    jwt_secret_key: str = "PiEfe4i7Rd0x5Mpme4bVvXgmUzHAXu9a5N0rf2VOTDC"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:3000"

    storage_backend: str = "local"
    upload_dir: str = "./data/uploads"
    report_dir: str = "./data/reports"
    processing_dir: str = "./data/processing"
    log_dir: str = "./data/logs"
    backend_public_url: str = "http://localhost:8085"

    s3_bucket: str | None = None
    s3_upload_prefix: str = "uploads/tasks"
    s3_report_prefix: str = "reports/projects"
    aws_region: str = "ap-southeast-1"

    admin_email: str = "admin@taskhub.local"
    admin_password: str = "Admin123!"
    admin_full_name: str = "TaskHub Admin"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
