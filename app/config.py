from pathlib import Path
from typing import Literal

from aiogram_i18n.cores.fluent_runtime_core import FluentRuntimeCore
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Telegram
    TELEGRAM_BOT_TOKEN: SecretStr
    WEBHOOK_URL: str
    WEBHOOK_PATH: str = "/webhook"

    # Database (PostgreSQL)
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # AI & External APIs
    OPENAI_API_KEY: SecretStr | None = None

    LLM_TEXT_MODEL: str = "gpt-4o-mini"
    LLM_VISION_MODEL: str = "gpt-4o-mini"
    LLM_VOICE_MODEL: str = "whisper-1"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    DETAIL_IMAGE_QUALITY: Literal["low", "high", "auto"] = "low"

    # Pinecone vector store settings
    PINECONE_API_KEY: SecretStr | None = None
    PINECONE_INDEX_NAME: str = "optifood"
    PINECONE_SIMILARITY_THRESHOLD: float = 0.75
    PINECONE_INDEX_HOST: str
    # Пошук продуктів (Rapidfuzz)
    FUZZY_CACHE_LIMIT: int = 10000
    FUZZY_SEARCH_THRESHOLD: float = 85.0
    # App Settings
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "development"
    SENTRY_DSN: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True, extra="ignore"
    )

    @property
    def database_url(self) -> str:
        """Формує DSN для asyncpg."""
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

    @property
    def i18n_core(self) -> FluentRuntimeCore:
        """Ледача ініціалізація ядра перекладів."""
        if not hasattr(self, "_i18n_core"):
            self._i18n_core = FluentRuntimeCore(path="app/locales/{locale}/LC_MESSAGES")
        return self._i18n_core


# Створюємо глобальний об'єкт налаштувань
settings = Settings()  # type: ignore
