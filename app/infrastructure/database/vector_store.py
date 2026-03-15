import hashlib
import logging
from typing import Any, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class VectorStore:
    """
    Семантичний пошук продуктів (Level 2 Pipeline).
    Чистий асинхронний клієнт Pinecone без блокувань.
    """

    _http_client: httpx.AsyncClient | None = None

    @classmethod
    def _get_http_client(cls) -> httpx.AsyncClient:
        if cls._http_client is None:
            # Створюємо один клієнт на весь життєвий цикл апки для Connection Pooling
            cls._http_client = httpx.AsyncClient(timeout=10.0)
        return cls._http_client

    @classmethod
    async def save_food_from_dto(
        cls, search_query: str, embedding: list[float], item: dict
    ) -> bool:
        """Створює вектор з DTO та ізолює логіку генерації ID."""
        clean_query = search_query.strip().lower()
        vector_id = f"vec_{hashlib.md5(clean_query.encode()).hexdigest()}"

        metadata = {
            "name": item.get("name", clean_query),
            "brand": item.get("brand", "AI_Generated"),
            "calories_per_100g": item.get("calories_per_100g", 0.0),
            "protein_per_100g": item.get("protein_per_100g", 0.0),
            "fat_per_100g": item.get("fat_per_100g", 0.0),
            "carbs_per_100g": item.get("carbs_per_100g", 0.0),
            "default_weight": float(item.get("grams_per_unit", 100.0)),
        }
        return await cls.upsert_food(vector_id, embedding, metadata)

    @classmethod
    async def search_food(
        cls, query_embedding: list[float], top_k: int = 1
    ) -> dict | None:
        if not settings.PINECONE_API_KEY:
            logger.error("PINECONE_API_KEY is not configured.")
            return None

        # ЖОРСТКА ОЧИСТКА ХОСТА ВІД СМІТТЯ
        clean_host = settings.PINECONE_INDEX_HOST.strip(" \"'/\r\n")
        url = f"https://{clean_host}/query"
        headers = {"Api-Key": settings.PINECONE_API_KEY.get_secret_value()}
        payload = {"vector": query_embedding, "topK": top_k, "includeMetadata": True}

        try:
            client = cls._get_http_client()
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()

            data = response.json()
            matches = data.get("matches", [])

            if (
                matches
                and matches[0]["score"] >= settings.PINECONE_SIMILARITY_THRESHOLD
            ):
                return matches[0]["metadata"]
            return None
        except Exception as e:
            logger.error(f"Pinecone HTTP Search Error: {e}")
            return None

    @classmethod
    async def upsert_food(
        cls, vector_id: str, embedding: list[float], metadata: dict
    ) -> bool:
        if not settings.PINECONE_API_KEY:
            logger.error("PINECONE_API_KEY is not configured.")
            return False
        # ЖОРСТКА ОЧИСТКА ХОСТА ВІД СМІТТЯ
        clean_host = settings.PINECONE_INDEX_HOST.strip(" \"'/\r\n")
        url = f"https://{clean_host}/vectors/upsert"
        headers = {"Api-Key": settings.PINECONE_API_KEY.get_secret_value()}

        # Pinecone вимагає щоб всі значення метаданих були рядками, числами або списками рядків
        clean_metadata = {
            k: float(v) if isinstance(v, (int, float)) else str(v)
            for k, v in metadata.items()
            if v is not None
        }

        payload = {
            "vectors": [
                {"id": vector_id, "values": embedding, "metadata": clean_metadata}
            ]
        }

        try:
            client = cls._get_http_client()
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Pinecone HTTP Upsert Error: {e}")
            return False
