import hashlib
import re

from app.core.constants import CACHE_TTL_NEGATIVE_SEC, CACHE_TTL_SUCCESS_SEC
from app.core.services.ai_service import AIService
from app.core.services.nutrition_service import NutritionService
from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.redis_client import FoodCache
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.vector_store import VectorStore


class FoodOrchestrator:
    """
    Чистий пайплайн розпізнавання (Regex -> Cache -> Vector DB -> LLM).
    Жодних AsyncSession та баз даних. Відповідає ЛИШЕ за ідентифікацію їжі.
    """

    @classmethod
    async def process_text_log(
        cls, text: str, user_language: str = "uk"
    ) -> list | dict:
        # 1. Спроба швидкого парсингу (Level 1)
        parsed_data = FoodParserPipeline.parse_simple_query(text, locale=user_language)

        if parsed_data:
            search_query = parsed_data["food_name"]
        else:
            search_query = normalizer.normalize(
                text.lower().strip(), locale=user_language
            )

        # 2. Визначення складності запиту
        is_complex = len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            word in text for word in [" і ", " та ", ",", " з ", " and ", " with "]
        )

        items = None
        embedding = None

        # 3. Стратегія пошуку (Кеш -> Vector DB -> LLM)
        if not is_complex:
            # Кеш
            cached_result = await FoodCache.get_cached_food(search_query)

            if cached_result is not None:
                if len(cached_result) == 0:
                    # Спрацював негативний кеш: запит вже був визнаний сміттям
                    return {"status": "error", "message": "recognition_failed"}

                items = cached_result
                cls._apply_parsed_amounts(items, parsed_data)
            else:
                # LEVEL 2: Семантичний пошук через Pinecone (Vector DB)
                embedding = await AIService.generate_embedding(search_query)
                if embedding:
                    vector_result = await VectorStore.search_food(embedding)
                    if vector_result:
                        items = [
                            cls._convert_vector_to_item(vector_result, parsed_data)
                        ]

        # 4. Fallback до LLM (Level 3)
        if items is None:
            items = await analyze_food_text(text, user_language=user_language)

            if not items:
                # Негативне кешування сміттєвих запитів
                if not is_complex:
                    await FoodCache.set_cached_food(search_query, [], ttl_seconds=900)
                return {"status": "error", "message": "recognition_failed"}

            # Кешуємо успішні запити в Redis та Pinecone
            if not is_complex:
                await FoodCache.set_cached_food(search_query, items)

                # --- ДОДАНО: ЗБЕРЕЖЕННЯ У ВЕКТОРНУ БАЗУ ---
                # Якщо ми маємо вектор (він згенерований вище) і це одиночний продукт
                if embedding and len(items) == 1:
                    item = items[0]

                    # Формуємо плоский словник метаданих для Pinecone
                    metadata = {
                        "name": item.get("name", "Unknown"),
                        "brand": item.get("brand", "AI_Generated"),
                        "calories_per_100g": item.get("calories_per_100g", 0.0),
                        "protein_per_100g": item.get("protein_per_100g", 0.0),
                        "fat_per_100g": item.get("fat_per_100g", 0.0),
                        "carbs_per_100g": item.get("carbs_per_100g", 0.0),
                        "default_weight": float(item.get("grams_per_unit", 100.0)),
                    }

                    # Створюємо унікальний ID для вектора на основі нормалізованого запиту
                    import hashlib

                    vector_id = f"vec_{hashlib.md5(search_query.encode()).hexdigest()}"

                    # ВИПРАВЛЕНО: Жодних create_task. Чекаємо завершення запису.
                    await VectorStore.upsert_food(vector_id, embedding, metadata)

        return items

    @classmethod
    async def process_voice_log(cls, voice_bytes: bytes, user_language: str) -> dict:
        transcribed_text = await transcribe_voice(voice_bytes, user_language)
        if not transcribed_text:
            return {"status": "error", "message": "voice_recognition_failed"}

        result = await cls.process_text_log(transcribed_text, user_language)

        if isinstance(result, dict) and result.get("status") == "error":
            result["transcribed_text"] = transcribed_text
            return result

        return {
            "status": "success",
            "items": result,
            "transcribed_text": transcribed_text,
        }

    @classmethod
    async def process_image_log(cls, image_bytes: bytes, user_language: str) -> dict:
        # LEVEL 1: Швидкий пошук штрих-коду
        barcode = detect_barcode(image_bytes)
        if barcode:
            product_info = await fetch_from_openfoodfacts(barcode)
            if product_info:
                return {
                    "status": "barcode_found",
                    "barcode": barcode,
                    "product": product_info,
                }
            return {
                "status": "error",
                "message": "barcode_not_found_in_db",
                "barcode": barcode,
            }

        # LEVEL 2: AI Vision (якщо штрих-коду немає)
        items = await analyze_food_image(image_bytes, user_language)
        if not items:
            return {"status": "error", "message": "vision_recognition_failed"}

        return {"status": "success", "items": items}

    @classmethod
    def _apply_parsed_amounts(cls, items: list, parsed_data: dict | None) -> None:
        """Оновлює кількість та одиниці виміру для закешованих ітемів."""
        if not parsed_data:
            for item in items:
                item["amount"] = 100.0
                item["unit"] = "г"
                item["grams_per_unit"] = 1.0
            return

        for item in items:
            item["amount"] = parsed_data["amount"]
            item["unit"] = parsed_data["unit"]

            # Захист від занадто малої ваги для штучних продуктів
            if (
                parsed_data["unit"] == "шт"
                and float(item.get("grams_per_unit", 1.0)) <= 1.0
            ):
                item["grams_per_unit"] = 100.0

    @classmethod
    def _convert_vector_to_item(
        cls, vector_metadata: dict, parsed_data: dict | None
    ) -> dict:
        """Перетворює метадані з Pinecone у стандартизований словник ітема."""
        amount = parsed_data["amount"] if parsed_data else 100.0
        unit = parsed_data["unit"] if parsed_data else "г"

        grams_per_unit = 1.0
        if unit != "г":
            grams_per_unit = float(vector_metadata.get("default_weight", 100.0))

            # ЖОРСТКИЙ ФІКС: Захист від отруєної ваги у векторній базі
            if unit in ["шт", "штук"] and grams_per_unit <= 1.0:
                grams_per_unit = 100.0

        return {
            "name": vector_metadata.get("name", "Unknown"),
            "brand": vector_metadata.get("brand", "Vector DB"),
            "calories_per_100g": float(vector_metadata.get("calories_per_100g", 0)),
            "protein_per_100g": float(vector_metadata.get("protein_per_100g", 0)),
            "fat_per_100g": float(vector_metadata.get("fat_per_100g", 0)),
            "carbs_per_100g": float(vector_metadata.get("carbs_per_100g", 0)),
            "barcode": vector_metadata.get("barcode", ""),
            "amount": amount,
            "unit": unit,
            "grams_per_unit": grams_per_unit,
            "source": "vector_db",
        }
