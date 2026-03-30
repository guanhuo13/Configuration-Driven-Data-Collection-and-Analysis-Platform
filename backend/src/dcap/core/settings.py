from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "data-collection-analysis-platform"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    workspace_root: str = "."
    default_run_prefix: str = "run"

    model_config = SettingsConfigDict(
        env_prefix="DCAP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
