import logging

from rapidfuzz import fuzz, process

from app.core.ports.food_search import IFuzzyIndex

logger = logging.getLogger(__name__)


class FuzzyProductIndex(IFuzzyIndex):
    """
    In-memory індекс для fuzzy-пошуку продуктів.

    ФІКС: видалено залежність від UnitOfWork.
    Інфраструктурний клас (кеш) не повинен залежати від іншого
    інфраструктурного класу (БД). Тепер приймає вже готові дані —
    витягування з БД виконує Composition Root (worker/tasks.py).
    """

    def __init__(self, threshold: float = 85.0):
        self._index: dict[int, str] = {}
        self.threshold = threshold

    def load(self, items: list[tuple[int, str]]) -> None:
        """
        Завантажує індекс із підготовлених даних.

        Args:
            items: список пар (product_id, product_name) —
                   саме той формат, що повертає
                   ProductRepository.get_top_products_for_cache()
        """
        self._index = {product_id: name.lower() for product_id, name in items}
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
