"""
config/settings.py — centralised application configuration
All env vars loaded here. Never import os.environ directly elsewhere.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Anthropic — stored server-side ONLY
    anthropic_api_key: str

    # App security
    app_secret_key: str
    app_api_key: str = "dev-api-key"   # frontend → backend auth header

    # CORS
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Rate limiting
    rate_limit_per_minute: int = 10
    rate_limit_burst: int = 20

    # Logging
    log_level: str = "INFO"
    log_file: str = "logs/qa-pipeline.log"

    # Pipeline
    default_model: str = "claude-sonnet-4-20250514"
    max_grounding_chars: int = 6000
    max_requirement_chars: int = 2000
    agent_timeout_seconds: int = 55
    agent_max_retries: int = 2

    @field_validator("anthropic_api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        if not v or not v.startswith("sk-ant-"):
            raise ValueError("ANTHROPIC_API_KEY must start with sk-ant-")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
