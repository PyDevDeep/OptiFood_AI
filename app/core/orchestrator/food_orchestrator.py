import logging
import re
from typing import Any, Dict, List, Optional

from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.redis_client import FoodCache

logger = logging.getLogger(__name__)


class FoodOrchestrator:
    """
    Координатор пайплайну розпізнавання їжі.
    Відповідає за логіку: Regex -> Cache -> AI Skills.
    БЕЗ залежностей від БД (AsyncSession).
    """

    @classmethod
    async def process_text_log(
        cls, text: str, user_language: str = "uk"
    ) -> List[Dict[str, Any]]:
        """
        Обробка текстового запиту.
        Повертає список розпізнаних продуктів з макросами (raw data).
        """
        # 1. Попередній парсинг (Regex) для вилучення кількості
        parsed_data = FoodParserPipeline.parse_simple_query(text, locale=user_language)

        # Визначаємо ключ для пошуку в кеші
        search_query = (
            parsed_data["food_name"]
            if parsed_data
            else normalizer.normalize(text.lower().strip(), locale=user_language)
        )

        # Перевірка на складний запит (декілька продуктів)
        is_complex = len(re.findall(r"\d+(?:[.,]\d+)?", text)) > 1 or any(
            word in text for word in [" і ", " та ", ",", " з ", " and ", " with "]
        )

        # 2. Рівень кешу (тільки для простих запитів)
        if not is_complex:
            cached_result = await FoodCache.get_cached_food(search_query)
            if cached_result is not None:
                if len(cached_result) == 0:
                    return []  # Негативний кеш (захист від спаму невідомими словами)

                cls._apply_parsed_amounts(cached_result, parsed_data)
                return cached_result

        # 3. Рівень AI (Виклик скіла, який використовує AIService)
        # Ми більше не робимо SQL similarity search тут, це робота для Vector DB у майбутньому
        items = await analyze_food_text(text, user_language=user_language)

        if not items:
            if not is_complex:
                # Зберігаємо порожній результат, щоб не смикати AI на те саме сміття
                await FoodCache.set_cached_food(search_query, [], ttl_seconds=900)
            return []

        # 4. Кешування успішного результату
        if not is_complex:
            await FoodCache.set_cached_food(search_query, items)

        return items

    @classmethod
    async def process_voice_log(
        cls, voice_bytes: bytes, user_language: str
    ) -> Dict[str, Any]:
        """Пайплайн: Whisper -> Text Pipeline."""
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
    async def process_image_log(
        cls, image_bytes: bytes, user_language: str
    ) -> Dict[str, Any]:
        """Пайплайн: Barcode -> Vision AI."""
        # Спочатку шукаємо штрих-код (найшвидший і найточніший метод)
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

        # Якщо штрих-коду немає — вмикаємо Vision AI
        items = await analyze_food_image(image_bytes, user_language)
        if not items:
            return {"status": "error", "message": "vision_recognition_failed"}

        return {"status": "success", "items": items}

    @classmethod
    def _apply_parsed_amounts(
        cls, items: List[Dict[str, Any]], parsed_data: Optional[Dict[str, Any]]
    ) -> None:
        """Накладає розпізнану кількість (г/шт) на дані з кешу."""
        if not parsed_data:
            # Дефолтні значення, якщо парсер не впорався
            for item in items:
                item.setdefault("amount", 100.0)
                item.setdefault("unit", "г")
                item.setdefault("grams_per_unit", 1.0)
            return

        for item in items:
            item["amount"] = parsed_data["amount"]
            item["unit"] = parsed_data["unit"]
            # Якщо одиниця "шт", а вага за одиницю не вказана — ставимо 100г як заглушку
            if (
                parsed_data["unit"] == "шт"
                and float(item.get("grams_per_unit", 1.0)) <= 1.0
            ):
                item["grams_per_unit"] = 100.0
