from pathlib import Path
from typing import Literal

from aiogram_i18n.cores.fluent_runtime_core import FluentRuntimeCore
from pydantic import Field, PrivateAttr, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    _i18n_core: FluentRuntimeCore | None = PrivateAttr(default=None)

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True, extra="ignore"
    )

    # --- App General ---
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    SENTRY_DSN: str | None = None
    DEFAULT_LOCALE: str = "en"
    DEFAULT_TIMEZONE: str = "Europe/Kyiv"
    DEFAULT_CAL_GOAL: int = 2000

    # --- Telegram ---
    TELEGRAM_BOT_TOKEN: SecretStr = Field(default=...)
    WEBHOOK_URL: str = Field(default=...)
    WEBHOOK_PATH: str = "/webhook"
    ADMIN_IDS: list[int] = Field(default_factory=list[int])
    PREMIUM_URL: str = Field(default=...)

    # --- Database ---
    DATABASE_URL: SecretStr = Field(default=...)

    # --- Database Connection Pool ---
    # Scaling recommendations:
    #   API process (bot):  DB_POOL_SIZE=5,  DB_MAX_OVERFLOW=10
    #   Worker process:     DB_POOL_SIZE=3,  DB_MAX_OVERFLOW=5
    #   (Taskiq worker processes tasks sequentially or with low concurrency,
    #    so a smaller pool is sufficient and won't exhaust Postgres connection limits)
    #
    # DB_POOL_RECYCLE=1800 ensures "dead" connections (dropped by
    # Postgres/PgBouncer after idle timeout) are recreated before
    # pool_pre_ping detects them under load.
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 1800  # seconds (30 min)

    # --- Redis ---
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379

    # --- OpenAI ---
    OPENAI_API_KEY: SecretStr = Field(default=...)
    LLM_TEXT_MODEL: str = "gpt-4o-mini"
    LLM_VISION_MODEL: str = "gpt-4o-mini"
    LLM_VOICE_MODEL: str = "whisper-1"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    DETAIL_IMAGE_QUALITY: Literal["low", "high", "auto"] = "low"

    # --- Pinecone ---
    PINECONE_API_KEY: SecretStr = Field(default=...)
    PINECONE_INDEX_HOST: str = Field(default=...)
    PINECONE_INDEX_NAME: str = "optifood"
    PINECONE_SIMILARITY_THRESHOLD: float = 0.75

    # --- Fuzzy Search Logic ---
    FUZZY_CACHE_LIMIT: int = 10000
    FUZZY_SEARCH_THRESHOLD: float = 85.0

    @property
    def database_url(self) -> str:
        """Return DATABASE_URL normalized for the asyncpg driver."""
        url = self.DATABASE_URL.get_secret_value()
        # Supabase returns postgres:// — normalize for asyncpg
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1).replace(
            "postgres://", "postgresql+asyncpg://", 1
        )
        # Append only if not already present
        if "prepared_statement_cache_size" not in url:
            sep = "&" if "?" in url else "?"
            url += f"{sep}prepared_statement_cache_size=0"
        return url

    @property
    def i18n_core(self) -> FluentRuntimeCore:
        """Lazily initialize and return the i18n core."""
        if self._i18n_core is None:
            base_dir = Path(__file__).resolve().parent
            # No *.ftl glob — the library discovers .ftl files in the directory itself
            locales_path = base_dir / "locales" / "{locale}" / "LC_MESSAGES"
            self._i18n_core = FluentRuntimeCore(path=str(locales_path))
        return self._i18n_core


settings = Settings()
