import json

from redis.asyncio import Redis

from app.config import settings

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
    async def set_cached_food(text: str, items: list, ttl_seconds: int = 86400):
        """
        Зберігає результат парсингу в Redis.
        За замовчуванням TTL (час життя) = 24 години (86400 секунд).
        """
        normalized_text = " ".join(text.lower().split())
        key = f"food_cache:{normalized_text}"

        # Конвертуємо список словників у JSON і зберігаємо з терміном дії
        await redis_client.setex(key, ttl_seconds, json.dumps(items))
