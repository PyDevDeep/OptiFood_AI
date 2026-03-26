from abc import ABC, abstractmethod
from typing import Optional


class IEmbeddingCache(ABC):
    """Абстрактний контракт для кешування векторних ембедингів."""

    @abstractmethod
    async def get_embedding(self, key: str) -> Optional[str]:
        pass

    @abstractmethod
    async def set_embedding(self, key: str, value: str, ttl: int) -> None:
        pass


class IRateLimiter(ABC):
    """Ізольований порт для контролю частоти запитів."""

    @abstractmethod
    async def acquire(self, key: str, limit: int, window_seconds: int) -> bool:
        """
        Перевіряє, чи не перевищено ліміт.
        Повертає True, якщо запит дозволено, False - якщо заблоковано.
        """
        pass


class IQuotaTracker(ABC):
    """Ізольований порт для підрахунку бізнес-квот користувачів."""

    @abstractmethod
    async def increment(self, key: str, ttl_seconds: int) -> int:
        """
        Збільшує лічильник на 1 та встановлює TTL (якщо ключ створюється).
        Повертає поточне значення лічильника після інкременту.
        """
        pass
