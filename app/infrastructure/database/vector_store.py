import logging
from typing import Optional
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
            if not getattr(settings, "PINECONE_API_KEY", None):
                logger.warning("Pinecone API key missing. Vector search is disabled.")
                return None
            from pinecone import Pinecone
            cls._client = Pinecone(api_key=settings.PINECONE_API_KEY.get_secret_value())
            cls._index = cls._client.Index(getattr(settings, "PINECONE_INDEX_NAME", "optifood"))
        return cls._index

    @classmethod
    async def search_food(cls, query_embedding: list[float], top_k: int = 1) -> Optional[dict]:
        """Виконує пошук найближчого вектора в Pinecone."""
        index = cls._get_index()
        if not index:
            return None

        try:
            result = index.query(
                vector=query_embedding,
                top_k=top_k,
                include_metadata=True
            )
            
            # Жорсткий поріг відсікання: віддаємо тільки дуже схожі результати
            if result.matches and result.matches[0].score > 0.85:
                return result.matches[0].metadata
            return None
        except Exception as e:
            logger.error(f"Vector DB search error: {e}")
            return None