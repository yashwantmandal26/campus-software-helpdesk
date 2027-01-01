"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    frappe_url: str = "http://127.0.0.1:8000"
    frappe_site_host: str = "helpdesk.localhost"
    frappe_api_key: str = ""
    frappe_api_secret: str = ""
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173"
    )
    frappe_timeout_seconds: float = 15.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_frappe_credentials(self) -> bool:
        return bool(
            self.frappe_api_key.strip()
            and self.frappe_api_secret.strip()
            and "replace_with" not in self.frappe_api_key
            and "replace_with" not in self.frappe_api_secret
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
