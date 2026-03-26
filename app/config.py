from pathlib import Path
from typing import Literal, Optional

from aiogram_i18n.cores.fluent_runtime_core import FluentRuntimeCore
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True, extra="ignore"
    )

    # --- App General ---
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    SENTRY_DSN: Optional[str] = None
    DEFAULT_LOCALE: str = "en"
    DEFAULT_TIMEZONE: str = "Europe/Kyiv"
    DEFAULT_CAL_GOAL: int = 2000

    # --- Telegram ---
    TELEGRAM_BOT_TOKEN: SecretStr = Field(default=...)
    WEBHOOK_URL: str = Field(default=...)
    WEBHOOK_PATH: str = "/webhook"
    ADMIN_IDS: list[int] = Field(default_factory=list)
    PREMIUM_URL: str = Field(default=...)

    # --- Database ---
    DATABASE_URL: SecretStr = Field(default=...)

    # --- Database Connection Pool ---
    # Рекомендації для масштабування:
    #   API-процес (бот):  DB_POOL_SIZE=5,  DB_MAX_OVERFLOW=10
    #   Worker-процес:     DB_POOL_SIZE=3,  DB_MAX_OVERFLOW=5
    #   (Taskiq worker обробляє таски послідовно або з малим concurrency,
    #    тому менший пул — достатньо і не вичерпує ліміт конектів Postgres)
    #
    # DB_POOL_RECYCLE=1800 гарантує що "мертві" з'єднання (скинуті
    # Postgres/PgBouncer після idle timeout) перестворюються до того,
    # як pool_pre_ping встигне їх виявити під навантаженням.
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 1800  # секунди (30 хв)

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
        """Повертає DATABASE_URL з підтримкою asyncpg драйвера."""
        url = self.DATABASE_URL.get_secret_value()
        # Supabase повертає postgres:// — нормалізуємо під asyncpg
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1).replace(
            "postgres://", "postgresql+asyncpg://", 1
        )
        # Додаємо якщо ще немає
        if "prepared_statement_cache_size" not in url:
            sep = "&" if "?" in url else "?"
            url += f"{sep}prepared_statement_cache_size=0"
        return url

    @property
    def i18n_core(self) -> FluentRuntimeCore:
        """Lazy-init для ядра перекладів."""
        if not hasattr(self, "_i18n_core"):
            from pathlib import Path

            base_dir = Path(__file__).resolve().parent
            # БЕЗ *.ftl — бібліотека сама шукає .ftl файли в папці
            locales_path = base_dir / "locales" / "{locale}" / "LC_MESSAGES"

            self._i18n_core = FluentRuntimeCore(path=str(locales_path))
        return self._i18n_core


settings = Settings()
