"""
Health O.K. – Central Application Settings

"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DB_", env_file=(".env", "../.env"), extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=5432)
    name: str = Field(default="healthok")
    user: str = Field(default="healthok_user")
    password: SecretStr = Field(default=SecretStr("healthok_pass"))
    pool_size: int = Field(default=10)
    max_overflow: int = Field(default=20)

    @property
    def async_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.user}:"
            f"{self.password.get_secret_value()}@{self.host}:{self.port}/{self.name}"
        )

    @property
    def sync_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.user}:"
            f"{self.password.get_secret_value()}@{self.host}:{self.port}/{self.name}"
        )

    def build_url(self) -> str:
        """Alias for async_url — used by Alembic env.py."""
        return self.async_url


class RedisSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="REDIS_", env_file=(".env", "../.env"), extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=6379)
    password: SecretStr | None = Field(default=None)
    db: int = Field(default=0)
    ttl_seconds: int = Field(default=3600)

    @property
    def url(self) -> str:
        auth = f":{self.password.get_secret_value()}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"


class JWTSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JWT_", env_file=(".env", "../.env"), extra="ignore")

    secret_key: SecretStr = Field(default=SecretStr("CHANGE_ME_IN_PRODUCTION_32_CHARS_MIN"))
    algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30)
    refresh_token_expire_days: int = Field(default=7)


class LLMSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    openai_api_key: SecretStr = Field(default=SecretStr(""))
    google_api_key: SecretStr = Field(default=SecretStr(""))
    groq_api_key: SecretStr = Field(default=SecretStr(""))
    tavily_api_key: SecretStr = Field(default=SecretStr(""))

    primary_model: str = Field(default="gpt-4o-mini")
    fallback_model: str = Field(default="gpt-3.5-turbo")
    embedding_model: str = Field(default="text-embedding-3-small")
    max_tokens: int = Field(default=2048)
    temperature: float = Field(default=0.1)  # Low temp for medical accuracy


class ChromaSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CHROMA_", env_file=(".env", "../.env"), extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=8001)
    collection_name: str = Field(default="medical_knowledge")
    persist_directory: str = Field(default="./chroma_data")


class LangSmithSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LANGSMITH_", env_file=(".env", "../.env"), extra="ignore")

    api_key: SecretStr | None = Field(default=None)
    project: str = Field(default="health-ok")
    tracing_enabled: bool = Field(default=False)


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = Field(default="Health O.K.")
    app_version: str = Field(default="1.0.0")
    environment: Literal["development", "staging", "production"] = Field(default="development")
    debug: bool = Field(default=False)
    api_prefix: str = Field(default="/api/v1")
    allowed_origins: list[str] = Field(default=["http://localhost:3000", "http://localhost:5173"])
    rate_limit_requests: int = Field(default=100)
    rate_limit_window_seconds: int = Field(default=60)
    log_level: str = Field(default="INFO")

    # Confidence threshold below which HITL is triggered
    hitl_confidence_threshold: float = Field(default=0.75)

    # Max context tokens for RAG retrieval
    rag_max_context_tokens: int = Field(default=4096)
    rag_top_k: int = Field(default=5)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                return json.loads(v)
            return [x.strip() for x in v.split(",") if x.strip()]
        return v

    @field_validator("environment", mode="before")
    @classmethod
    def normalize_env(cls, v: str) -> str:
        return v.lower()


class Settings(BaseSettings):
    """Aggregated settings object — single source of truth."""

    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app: AppSettings = Field(default_factory=AppSettings)
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    jwt: JWTSettings = Field(default_factory=JWTSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    chroma: ChromaSettings = Field(default_factory=ChromaSettings)
    langsmith: LangSmithSettings = Field(default_factory=LangSmithSettings)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Returns a cached singleton Settings instance.
    Use FastAPI Depends(get_settings) for injection.
    """
    return Settings()
