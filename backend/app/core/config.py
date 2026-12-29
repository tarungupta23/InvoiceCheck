"""Typed application settings. Process variables override backend/.env."""

from pathlib import Path

from pydantic import AliasChoices, Field, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    DATABASE_URL: SecretStr
    DATABASE_URL_UNPOOLED: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("DATABASE_URL_UNPOOLED", "DIRECT_DATABASE_URL", "DIRECT_URL"),
    )
    JWT_SECRET: SecretStr = Field(min_length=1)
    GEMINI_API_KEY: SecretStr
    GEMINI_MODEL: str = "gemini-3.5-flash"
    FRONTEND_URL: str
    MAX_UPLOAD_MB: PositiveInt
    MAX_UPLOAD_PAGES: PositiveInt


settings = Settings()
