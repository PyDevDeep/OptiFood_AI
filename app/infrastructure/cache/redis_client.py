import json

from redis.asyncio import Redis

from app.config import settings
from app.core.constants import CACHE_TTL_NEGATIVE_SEC, CACHE_TTL_SUCCESS_SEC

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
        """Шукає нормалізований текст у Redis та повертає типізовані DTO."""
        normalized_text = " ".join(text.lower().split())
        key = f"food_cache:{normalized_text}"

        cached_data = await redis_client.get(key)
        if cached_data:
            from app.schemas.food import FoodItemDTO

            raw_items = json.loads(cached_data)
            # Відновлюємо жорстку типізацію після виходу з кешу
            return [FoodItemDTO(**item) for item in raw_items]

        return None

    @staticmethod
    async def set_cached_food(text: str, items: list, is_negative: bool = False):
        """Інкапсулює політику TTL та серіалізує DTO."""
        normalized_text = " ".join(text.lower().split())
        key = f"food_cache:{normalized_text}"
        
        ttl = CACHE_TTL_NEGATIVE_SEC if is_negative or not items else CACHE_TTL_SUCCESS_SEC
        
        # Конвертуємо Pydantic моделі у словники. 
        # Перевірка hasattr захищає код, якщо сюди випадково потрапить звичайний dict або порожній список.
        serialized_items = [
            item.model_dump() if hasattr(item, "model_dump") else item 
            for item in items
        ]
        
        await redis_client.setex(key, ttl, json.dumps(serialized_items))
