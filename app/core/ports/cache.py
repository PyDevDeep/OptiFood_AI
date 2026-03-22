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
