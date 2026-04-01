from abc import ABC, abstractmethod
from typing import Optional


class IEmbeddingCache(ABC):
    """Abstract contract for caching vector embeddings."""

    @abstractmethod
    async def get_embedding(self, key: str) -> Optional[str]:
        """Return a cached embedding string, or None if not present."""
        pass

    @abstractmethod
    async def set_embedding(self, key: str, value: str, ttl: int) -> None:
        """Store an embedding string with the given TTL in seconds."""
        pass


class IRateLimiter(ABC):
    """Isolated port for request-rate control."""

    @abstractmethod
    async def acquire(self, key: str, limit: int, window_seconds: int) -> bool:
        """Return True if the request is allowed, False if rate-limited."""
        pass


class IQuotaTracker(ABC):
    """Isolated port for counting per-user business quotas."""

    @abstractmethod
    async def increment(self, key: str, ttl_seconds: int) -> int:
        """Increment the counter by 1 (setting TTL on creation) and return the new value."""
        pass
