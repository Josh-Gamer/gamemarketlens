"""Typed application configuration loaded from environment variables or .env."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Provider settings with an offline-safe default."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    provider: Literal["mock", "openai"] = Field(
        default="mock", validation_alias="GMI_PROVIDER"
    )
    openai_api_key: SecretStr | None = Field(
        default=None, validation_alias="OPENAI_API_KEY"
    )
    openai_model: str | None = Field(default=None, validation_alias="OPENAI_MODEL")
    research_report_provider: Literal["mock", "openai"] = Field(
        default="mock",
        validation_alias="GMI_RESEARCH_REPORT_PROVIDER",
    )
    research_report_openai_model: str | None = Field(
        default=None,
        validation_alias="GMI_RESEARCH_REPORT_OPENAI_MODEL",
    )
    igdb_client_id: str | None = Field(
        default=None, validation_alias="GMI_IGDB_CLIENT_ID"
    )
    igdb_client_secret: SecretStr | None = Field(
        default=None, validation_alias="GMI_IGDB_CLIENT_SECRET"
    )
    project_storage_root: Path | None = Field(
        default=None,
        validation_alias="GMI_PROJECT_STORAGE_ROOT",
    )
    report_history_root: Path | None = Field(
        default=None,
        validation_alias="GMI_REPORT_HISTORY_ROOT",
    )
    database_url: SecretStr | None = Field(
        default=None,
        validation_alias="GMI_DATABASE_URL",
    )

    @field_validator(
        "openai_api_key",
        "openai_model",
        "research_report_openai_model",
        "igdb_client_id",
        "igdb_client_secret",
        "project_storage_root",
        "report_history_root",
        "database_url",
        mode="before",
    )
    @classmethod
    def empty_string_is_unset(cls, value: object) -> object:
        """Treat blank optional values in .env.example as unconfigured."""

        if isinstance(value, str) and not value.strip():
            return None
        return value


def load_settings(env_file: str | Path | None = ".env") -> AppSettings:
    """Load settings without requiring a .env file to exist."""

    return AppSettings(_env_file=env_file)  # type: ignore[call-arg]
