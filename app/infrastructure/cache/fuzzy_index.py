import logging

from rapidfuzz import fuzz, process

from app.core.ports.food_search import IFuzzyIndex
from app.infrastructure.database.uow import UnitOfWork

logger = logging.getLogger(__name__)


class FuzzyProductIndex(IFuzzyIndex):
    def __init__(self, threshold: float = 85.0):
        self._index: dict[int, str] = {}
        self.threshold = threshold

    async def load_from_db(self, uow: UnitOfWork, limit: int = 10000):
        """Завантажує дані з БД. Викликається при старті застосунку."""
        logger.info(f"Завантаження Топ-{limit} продуктів у Fuzzy Index...")
        items = await uow.products.get_top_products_for_cache(limit=limit)
        self._index = {item[0]: item[1].lower() for item in items}
        logger.info(
            f"Fuzzy Index ініціалізовано. Завантажено {len(self._index)} продуктів."
        )

    def search(self, query: str) -> int | None:
        if not self._index:
            return None

        clean_query = query.lower().strip()
        match = process.extractOne(clean_query, self._index, scorer=fuzz.WRatio)

        if match:
            matched_string, score, product_id = match
            if score >= self.threshold:
                return product_id
        return None
