"""Application settings loaded from environment variables (prefix ``KRYVANTA_``)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="KRYVANTA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "test", "production"] = "development"
    log_level: LogLevel = "INFO"
    log_json: bool = False

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Directory holding the official dataset. Kept outside Git, never modified.
    data_dir: Path | None = None
    # Which corpus to analyse: the curated export (data_dir) or the public OKR
    # release extracted by scripts/fetch_okr.sh (okr_dir).
    data_source: Literal["export", "okr"] = "export"
    okr_dir: Path = Path("data/raw/okr/extracted/open-khipu-repository-2.1.0/data")
    # Experiment runs and cached derived artifacts (gitignored, reproducible).
    results_dir: Path = Path("results")

    # Load corpus and start the default ranking at startup (skipped in tests).
    warmup: bool = True

    # Research assistant. "auto" uses Anthropic when credentials exist, else offline.
    llm_provider: Literal["auto", "anthropic", "offline"] = "auto"
    llm_model: str = "claude-opus-5-5"
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"

    @field_validator("data_dir", mode="before")
    @classmethod
    def _empty_data_dir_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
