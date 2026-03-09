import asyncio
import logging
from typing import Any, Optional, cast

from app.config import settings

logger = logging.getLogger(__name__)


class VectorStore:
    """
    Семантичний пошук продуктів (Level 2 Pipeline).
    Асинхронна обгортка для синхронного клієнта Pinecone.
    """

    _client = None
    _index = None

    @classmethod
    def _get_index(cls):
        # Відкладена ініціалізація
        if cls._index is None:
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
        """Виконує пошук найближчого вектора в Pinecone без блокування Event Loop."""
        try:
            index = cls._get_index()
            if not index:
                return None

            # ЖОРСТКИЙ ФІКС: Виконуємо синхронний I/O запит в окремому потоці
            raw_result = await asyncio.to_thread(
                index.query, vector=query_embedding, top_k=top_k, include_metadata=True
            )
            result = cast(Any, raw_result)

            # Жорсткий поріг відсікання
            if (
                result.matches
                and result.matches[0].score > settings.PINECONE_SIMILARITY_THRESHOLD
            ):
                return result.matches[0].metadata
            return None
        except Exception as e:
            logger.error(f"Vector DB search error: {e}")
            return None

    @classmethod
    async def upsert_food(
        cls, food_id: str, embedding: list[float], metadata: dict
    ) -> bool:
        """Зберігає новий вектор без блокування Event Loop."""
        try:
            index = cls._get_index()
            if not index:
                return False

            clean_metadata = {
                k: float(v) if isinstance(v, (int, float)) else str(v)
                for k, v in metadata.items()
                if v is not None
            }

            # ЖОРСТКИЙ ФІКС: Виконуємо синхронний I/O запит в окремому потоці
            await asyncio.to_thread(
                index.upsert,
                vectors=[
                    {
                        "id": food_id,
                        "values": embedding,
                        "metadata": clean_metadata,
                    }
                ],
            )
            return True
        except Exception as e:
            logger.error(f"Vector DB upsert error: {e}")
            return False
