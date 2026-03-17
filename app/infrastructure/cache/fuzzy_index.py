import logging

from rapidfuzz import fuzz, process

from app.config import settings
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork

logger = logging.getLogger(__name__)


class FuzzyProductIndex:
    """
    In-Memory L1 кеш для миттєвого нечіткого пошуку базових продуктів.
    Відповідає виключно за утримання словника та алгоритм Левенштейна.
    """

    _index: dict[int, str] = {}

    @classmethod
    async def initialize(cls, limit: int = settings.FUZZY_CACHE_LIMIT):
        """
        Завантажує топ продуктів з БД в оперативну пам'ять.
        Має викликатися один раз при старті додатку (lifespan/worker startup).
        """
        logger.info(f"Завантаження Топ-{limit} продуктів у Fuzzy Index...")
        async with UnitOfWork(AsyncSessionLocal) as uow:
            items = await uow.products.get_top_products_for_cache(limit=limit)

            cls._index = {item[0]: item[1].lower() for item in items}

        logger.info(
            f"Fuzzy Index успішно ініціалізовано. Завантажено {len(cls._index)} продуктів."
        )

    @classmethod
    def search(
        cls, query: str, threshold: float = settings.FUZZY_SEARCH_THRESHOLD
    ) -> int | None:
        """
        Миттєвий синхронний пошук по кешу.
        Повертає product_id або None, якщо збіг менше порогу.
        """
        if not cls._index:
            logger.warning("Fuzzy Index порожній! Можливо, він не був ініціалізований.")
            return None

        clean_query = query.lower().strip()

        match = process.extractOne(clean_query, cls._index, scorer=fuzz.WRatio)

        if match:
            matched_string, score, product_id = match
            if score >= threshold:
                logger.debug(
                    f"Rapidfuzz знайшов: '{clean_query}' -> '{matched_string}' (Score: {score:.1f}%)"
                )
                return product_id

        return None
