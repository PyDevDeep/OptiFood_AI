import hashlib
import logging

import httpx

from app.core.ports.food_search import IVectorStore
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


class PineconeVectorStore(IVectorStore):
    def __init__(self, http_client: httpx.AsyncClient, api_key: str, index_host: str):
        self.client = http_client
        self.api_key = api_key
        # ЖОРСТКА ОЧИСТКА ХОСТА ВІД СМІТТЯ
        self.index_host = index_host.strip(" \"'/\r\n")

    async def save_food_from_dto(
        self, search_query: str, embedding: list[float], item: FoodItemDTO
    ) -> bool:
        clean_query = search_query.strip().lower()
        vector_id = f"vec_{hashlib.md5(clean_query.encode()).hexdigest()}"

        metadata = {
            "name": item.name or clean_query,
            "brand": item.brand or "AI_Generated",
            "calories_per_100g": float(item.calories_per_100g),
            "protein_per_100g": float(item.protein_per_100g),
            "fat_per_100g": float(item.fat_per_100g),
            "carbs_per_100g": float(item.carbs_per_100g),
            "default_weight": float(item.grams_per_unit),
            "source": item.source,
        }
        return await self._upsert_food(vector_id, embedding, metadata)

    async def search_food(
        self, query_embedding: list[float], top_k: int = 1
    ) -> FoodItemDTO | None:
        if not self.api_key:
            return None

        url = f"https://{self.index_host}/query"
        headers = {"Api-Key": self.api_key}
        payload = {"vector": query_embedding, "topK": top_k, "includeMetadata": True}

        try:
            response = await self.client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            matches = response.json().get("matches", [])

            if matches and matches[0]["score"] >= 0.75:
                # 1. Витягуємо метадані
                raw_match = matches[0].get("metadata", {})

                # 2. Формуємо та повертаємо чистий DTO
                return FoodItemDTO(
                    name=raw_match.get("name", "Unknown"),
                    brand=raw_match.get("brand"),
                    calories_per_100g=float(raw_match.get("calories_per_100g", 0.0)),
                    protein_per_100g=float(raw_match.get("protein_per_100g", 0.0)),
                    fat_per_100g=float(raw_match.get("fat_per_100g", 0.0)),
                    carbs_per_100g=float(raw_match.get("carbs_per_100g", 0.0)),
                    grams_per_unit=float(raw_match.get("default_weight", 100.0)),
                    source=raw_match.get("source", "vector_db"),
                )

            # Якщо нічого не знайдено або скор занизький
            return None

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                logger.error(
                    "🚨 PINECONE RATE LIMIT (429): Перевищено квоту пошуку! Зменш навантаження."
                )
            else:
                logger.error(
                    f"Pinecone HTTP Status Error: {e.response.status_code} - {e}"
                )
        except Exception as e:
            logger.error(f"Pinecone HTTP Search Error: {e}")

        return None

    async def _upsert_food(
        self, vector_id: str, embedding: list[float], metadata: dict
    ) -> bool:
        if not self.api_key:
            return False

        url = f"https://{self.index_host}/vectors/upsert"
        headers = {"Api-Key": self.api_key}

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
            response = await self.client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            matches = response.json().get("matches", [])
            if matches and matches[0]["score"] >= 0.75:
                return matches[0]["metadata"]
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                logger.error(
                    "🚨 PINECONE RATE LIMIT (429): Перевищено квоту пошуку! Зменш навантаження."
                )
            else:
                logger.error(
                    f"Pinecone HTTP Status Error: {e.response.status_code} - {e}"
                )
        except Exception as e:
            logger.error(f"Pinecone HTTP Search Error: {e}")
        return False
