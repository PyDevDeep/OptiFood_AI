import re

from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.redis_client import FoodCache


class FoodOrchestrator:
    """
    Чистий пайплайн розпізнавання (AI + Cache).
    Жодних AsyncSession та баз даних. Відповідає ЛИШЕ за ідентифікацію їжі.
    """

    @classmethod
    async def process_text_log(
        cls, text: str, user_language: str = "uk"
    ) -> list | None:
        parsed_data = FoodParserPipeline.parse_simple_query(text, locale=user_language)
        search_query = (
            parsed_data["food_name"]
            if parsed_data
            else normalizer.normalize(text.lower().strip(), locale=user_language)
        )

        is_complex = len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            word in text for word in [" і ", " та ", ",", " з ", " and ", " with "]
        )

        # 1. Кеш
        if not is_complex:
            cached_result = await FoodCache.get_cached_food(search_query)
            if cached_result is not None:
                if len(cached_result) == 0:
                    return []  # Негативний кеш (сміття)
                cls._apply_parsed_amounts(cached_result, parsed_data)
                return cached_result

        # 2. LLM (БД pg_trgm вирізано як милицю)
        items = await analyze_food_text(text, user_language=user_language)

        if items is None:
            if not is_complex:
                await FoodCache.set_cached_food(search_query, [], ttl_seconds=900)
            return []

        if not is_complex:
            await FoodCache.set_cached_food(search_query, items)

        return items

    @classmethod
    async def process_voice_log(cls, voice_bytes: bytes, user_language: str) -> dict:
        transcribed_text = await transcribe_voice(voice_bytes, user_language)
        if not transcribed_text:
            return {"status": "error", "message": "voice_recognition_failed"}

        items = await cls.process_text_log(transcribed_text, user_language)
        return {
            "status": "success",
            "items": items,
            "transcribed_text": transcribed_text,
        }

    @classmethod
    async def process_image_log(cls, image_bytes: bytes, user_language: str) -> dict:
        # Штрихкоди залишаємо на Level 1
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

        items = await analyze_food_image(image_bytes, user_language)
        if not items:
            return {"status": "error", "message": "vision_recognition_failed"}

        return {"status": "success", "items": items}

    @classmethod
    def _apply_parsed_amounts(cls, items: list, parsed_data: dict | None) -> None:
        if not parsed_data:
            for item in items:
                item["amount"], item["unit"], item["grams_per_unit"] = 100.0, "г", 1.0
            return

        for item in items:
            item["amount"] = parsed_data["amount"]
            item["unit"] = parsed_data["unit"]
            if (
                parsed_data["unit"] == "шт"
                and float(item.get("grams_per_unit", 1.0)) <= 1.0
            ):
                item["grams_per_unit"] = 100.0
