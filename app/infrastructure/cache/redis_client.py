import json

from redis.asyncio import Redis

from app.config import settings
from app.core.constants import CACHE_TTL_NEGATIVE_SEC, CACHE_TTL_SUCCESS_SEC
from app.core.ports.cache import IEmbeddingCache
from app.core.ports.food_search import IFoodCache
from app.schemas.food import FoodItemDTO

redis_client = Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0, decode_responses=True
)


class FoodCache(IFoodCache):
    """Реалізація кешу на базі Redis."""

    def __init__(self, redis_client: Redis):
        self.redis = redis_client

    @staticmethod
    def _build_key(text: str) -> str:
        # DRY FIX: побудова ключа винесена в єдиний приватний метод.
        # Раніше ідентична нормалізація `" ".join(text.lower().split())`
        # дублювалась у get_cached_food та set_cached_food.
        #
        # ВАЖЛИВО: TextRecognitionPipeline передає в cache вже нормалізований
        # search_query (результат normalizer.normalize()). FoodCache не повторює
        # нормалізацію — він лише будує ключ. Відповідальність за нормалізацію
        # тексту перед кешуванням залишається на стороні pipeline.
        return f"food_cache:{text}"

    async def get_cached_food(self, text: str) -> list[FoodItemDTO] | None:
        key = self._build_key(text)
        cached_data = await self.redis.get(key)
        if cached_data:
            raw_items = json.loads(cached_data)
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
        serialized_items = [
            item.model_dump() if hasattr(item, "model_dump") else item for item in items
        ]
        await self.redis.setex(key, ttl, json.dumps(serialized_items))


class RedisEmbeddingCache(IEmbeddingCache):
    """Реалізація кешу ембедингів на базі Redis."""

    def __init__(self, redis_client: Redis):
        self.redis = redis_client

    async def get_embedding(self, key: str) -> str | None:
        return await self.redis.get(key)

    async def set_embedding(self, key: str, value: str, ttl: int) -> None:
        await self.redis.setex(key, ttl, value)
