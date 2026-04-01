import logging

from rapidfuzz import fuzz, process

from app.core.ports.food_search import IFuzzyIndex

logger = logging.getLogger(__name__)


class FuzzyProductIndex(IFuzzyIndex):
    """In-memory fuzzy search index for products backed by rapidfuzz."""

    def __init__(self, threshold: float = 85.0):
        self._index: dict[int, str] = {}
        self.threshold = threshold

    def load(self, items: list[tuple[int, str]]) -> None:
        """Populate the index from a list of (product_id, product_name) pairs."""
        self._index = {product_id: name.lower() for product_id, name in items}
        logger.info(f"Fuzzy index loaded: {len(self._index)} products.")

    def search(self, query: str) -> int | None:
        if not self._index:
            return None

        clean_query = query.lower().strip()
        match = process.extractOne(clean_query, self._index, scorer=fuzz.WRatio)

        if match:
            matched_name, score, product_id = match
            if score >= self.threshold:
                # Reject if the matched name is much shorter than the query —
                # e.g. "лимон" should not match "живчик лимон" (branded drink)
                len_ratio = len(matched_name) / max(len(clean_query), 1)
                if len_ratio >= 0.6:
                    return product_id
        return None
