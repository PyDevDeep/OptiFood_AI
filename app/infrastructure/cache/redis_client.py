import json
from typing import Any, AsyncGenerator, cast

from redis.asyncio import Redis

from app.core.constants import CACHE_TTL_NEGATIVE_SEC, CACHE_TTL_SUCCESS_SEC
from app.core.ports.cache import IEmbeddingCache, IQuotaTracker, IRateLimiter
from app.core.ports.food_search import IFoodCache
from app.core.ports.task_queue import IPubSubSubscriber
from app.schemas.food import FoodItemDTO


class FoodCache(IFoodCache):
    """Redis-backed implementation of the food recognition cache."""

    def __init__(self, redis_client: Redis) -> None:
        self.redis = redis_client

    @staticmethod
    def _build_key(text: str) -> str:
        """Build a Redis key for the given (already-normalized) query text."""
        return f"food_cache:{text}"

    async def get_cached_food(self, text: str) -> list[FoodItemDTO] | None:
        key = self._build_key(text)
        cached_data = await self.redis.get(key)
        if cached_data:
            raw_items: list[dict[str, Any]] = json.loads(cached_data)
            return [FoodItemDTO(**item) for item in raw_items]
        return None

    async def set_cached_food(
        self, text: str, items: list[FoodItemDTO], is_negative: bool = False
    ) -> None:
        key = self._build_key(text)
        ttl = (
            CACHE_TTL_NEGATIVE_SEC
            if is_negative or not items
            else CACHE_TTL_SUCCESS_SEC
        )
        serialized_items = [item.model_dump() for item in items]
        await self.redis.setex(key, ttl, json.dumps(serialized_items))


class RedisEmbeddingCache(IEmbeddingCache):
    """Redis-backed implementation of the embedding cache."""

    def __init__(self, redis_client: Redis) -> None:
        self.redis = redis_client

    async def get_embedding(self, key: str) -> str | None:
        return await self.redis.get(key)

    async def set_embedding(self, key: str, value: str, ttl: int) -> None:
        await self.redis.setex(key, ttl, value)


class RedisRateLimiter(IRateLimiter):
    """Fixed-window rate limiter backed by a Redis pipeline."""

    def __init__(self, redis_client: Redis) -> None:
        self.redis = redis_client

    async def acquire(self, key: str, limit: int, window_seconds: int) -> bool:
        async with self.redis.pipeline(transaction=True) as pipe:  # type: ignore[misc]
            pipe.incr(key)
            # nx=True ensures the window TTL is anchored to the first request, not extended on each hit
            pipe.expire(key, window_seconds, nx=True)
            results: list[Any] = await pipe.execute()
            current_count: int = results[0]

        return current_count <= limit


class RedisQuotaTracker(IQuotaTracker):
    """Redis-backed business quota counter."""

    def __init__(self, redis_client: Redis) -> None:
        self.redis = redis_client

    async def increment(self, key: str, ttl_seconds: int) -> int:
        async with self.redis.pipeline(transaction=True) as pipe:  # type: ignore[misc]
            pipe.incr(key)
            # nx=True anchors TTL to the first request of the day; without it quotas would never reset
            pipe.expire(key, ttl_seconds, nx=True)
            results: list[Any] = await pipe.execute()
            return int(results[0])


class RedisPubSubSubscriber(IPubSubSubscriber):
    """Redis Pub/Sub implementation of the task-result subscriber."""

    def __init__(self, redis_client: Redis) -> None:
        self.redis = redis_client

    async def subscribe(self, channel: str) -> AsyncGenerator[dict[str, Any], None]:
        pubsub = self.redis.pubsub()  # type: ignore[no-untyped-call]
        await pubsub.subscribe(channel)  # type: ignore[misc]
        try:
            async for message in pubsub.listen():  # type: ignore[misc]
                msg: dict[str, Any] = message  # type: ignore[assignment]
                if msg["type"] == "message":
                    yield json.loads(cast(str, msg["data"]))
        finally:
            await pubsub.unsubscribe(channel)  # type: ignore[misc]
            await pubsub.close()
