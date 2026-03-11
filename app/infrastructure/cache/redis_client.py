import json

from redis.asyncio import Redis

from app.config import settings
from app.core.constants import CACHE_TTL_SUCCESS_SEC    , CACHE_TTL_NEGATIVE_SEC

# Ініціалізуємо асинхронний клієнт Redis.
redis_client = Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0, decode_responses=True
)


class FoodCache:
    """
    Клас для управління кешуванням розпізнаних продуктів.
    Зменшує кількість викликів до LLM для повторюваних запитів.
    """

    @staticmethod
    async def get_cached_food(text: str) -> list | None:
        """Шукає нормалізований текст у Redis."""
        # Нормалізуємо текст: переводимо в нижній регістр і прибираємо зайві пробіли
        normalized_text = " ".join(text.lower().split())
        key = f"food_cache:{normalized_text}"

        cached_data = await redis_client.get(key)
        if cached_data:
            return json.loads(cached_data)

        return None

    @staticmethod
    async def set_cached_food(text: str, items: list, is_negative: bool = False):
        """Інкапсулює політику TTL."""
        normalized_text = " ".join(text.lower().split())
        key = f"food_cache:{normalized_text}"
        
        # TTL зашитий в інфраструктурі, оркестратор про нього не знає
        ttl = CACHE_TTL_NEGATIVE_SEC if is_negative or not items else CACHE_TTL_SUCCESS_SEC
        
        await redis_client.setex(key, ttl, json.dumps(items))
