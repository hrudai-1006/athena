"""Central configuration for Athena."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Athena"
    app_env: str = Field(default="dev", alias="ATHENA_ENV")
    debug: bool = Field(default=True, alias="ATHENA_DEBUG")

    # Database
    database_url: str = Field(default="sqlite:///./athena.db", alias="DATABASE_URL")

    # WhatsApp Cloud API
    whatsapp_verify_token: str = Field(default="athena-verify-token", alias="WHATSAPP_VERIFY_TOKEN")
    whatsapp_access_token: str = Field(default="", alias="WHATSAPP_ACCESS_TOKEN")
    whatsapp_phone_number_id: str = Field(default="", alias="WHATSAPP_PHONE_NUMBER_ID")
    whatsapp_app_secret: str = Field(default="", alias="WHATSAPP_APP_SECRET")
    whatsapp_api_version: str = Field(default="v20.0", alias="WHATSAPP_API_VERSION")
    whatsapp_mock: bool = Field(default=True, alias="WHATSAPP_MOCK")

    # LLM providers (OpenAI-compatible)
    llm_provider: str = Field(default="mock", alias="LLM_PROVIDER")  # mock | nim | deepseek | openai
    nim_api_key: str = Field(default="", alias="NIM_API_KEY")
    nim_base_url: str = Field(default="https://integrate.api.nvidia.com/v1", alias="NIM_BASE_URL")
    nim_model: str = Field(default="meta/llama-3.1-70b-instruct", alias="NIM_MODEL")
    deepseek_api_key: str = Field(default="", alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(default="https://api.deepseek.com/v1", alias="DEEPSEEK_BASE_URL")
    deepseek_model: str = Field(default="deepseek-chat", alias="DEEPSEEK_MODEL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="https://api.openai.com/v1", alias="OPENAI_BASE_URL")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")

    # State compression
    window_size: int = Field(default=6, alias="WINDOW_SIZE")          # verbatim turns kept
    compress_after: int = Field(default=4, alias="COMPRESS_AFTER")     # compress when older than this
    max_summary_tokens: int = Field(default=256, alias="MAX_SUMMARY_TOKENS")

    # Performance
    llm_timeout: float = Field(default=30.0, alias="LLM_TIMEOUT")
    max_concurrency: int = Field(default=32, alias="MAX_CONCURRENCY")

    # Business
    currency: str = "USD"
    store_name: str = "Athena Store"

    root_dir: Path = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()