import logging
from typing import Any, Optional, cast

from app.config import settings

logger = logging.getLogger(__name__)


class VectorStore:
    """
    Семантичний пошук продуктів (Level 2 Pipeline).
    Замінює лексичну милицю pg_trgm на справжній векторний пошук.
    """

    _client = None
    _index = None

    @classmethod
    def _get_index(cls):
        # Відкладена ініціалізація, щоб не крашити апку, якщо ключа ще немає
        if cls._index is None:
            # if no key was configured we leave the vector search disabled
            if not settings.PINECONE_API_KEY:
                logger.warning("Pinecone API key missing. Vector search is disabled.")
                return None

            from pinecone import Pinecone

            cls._client = Pinecone(api_key=settings.PINECONE_API_KEY.get_secret_value())
            cls._index = cls._client.Index(settings.PINECONE_INDEX_NAME)
        return cls._index

    @classmethod
    async def search_food(
        cls, query_embedding: list[float], top_k: int = 1
    ) -> Optional[dict]:
        """Виконує пошук найближчого вектора в Pinecone."""
        index = cls._get_index()
        if not index:
            return None

        try:
            result = cast(
                Any,
                index.query(vector=query_embedding, top_k=top_k, include_metadata=True),
            )

            # Жорсткий поріг відсікання: віддаємо тільки дуже схожі результати
            if result.matches and result.matches[0].score > 0.85:
                return result.matches[0].metadata
            return None
            return None
        except Exception as e:
            logger.error(f"Vector DB search error: {e}")
            return None
