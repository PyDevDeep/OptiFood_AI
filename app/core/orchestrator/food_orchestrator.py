import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.redis_client import FoodCache
from app.infrastructure.database.repositories.meal_repository import MealRepository


class FoodOrchestrator:
    """
    Центральний вузол (роутер) для обробки запитів на логування їжі.
    Керує пайплайном: викликає потрібний AI-скіл -> передає результат у Repository для збереження.
    """

    async def process_text_log(
        self,
        text: str,
        user_telegram_id: int,
        session: AsyncSession,
        user_language: str = "uk",
    ) -> dict:
        # 1. Спроба швидкого парсингу (Level 1) з урахуванням локалі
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
        # 3. Стратегія пошуку (Кеш -> БД -> LLM)
        if not is_complex:
            cached_result = await FoodCache.get_cached_food(search_query)  # [cite: 88]

            # Перевіряємо саме на None, оскільки порожній список [] — це валідний негативний кеш
            if cached_result is not None:
                if len(cached_result) == 0:
                    # Спрацював негативний кеш: запит вже був визнаний сміттям
                    return {"status": "error", "message": "recognition_failed"}

                items = cached_result
                self._apply_parsed_amounts(items, parsed_data)  # [cite: 89]
            else:
                db_product = await MealRepository.find_product_by_name(
                    search_query, session
                )  # [cite: 89-90]
                if db_product:
                    items = [self._convert_db_to_item(db_product, parsed_data)]

        # 4. Fallback до LLM (Level 3)
        if items is None:
            items = await analyze_food_text(text, user_language=user_language)

            if not items:
                # Негативне кешування: зберігаємо сміттєві запити на 15 хвилин
                if not is_complex:
                    await FoodCache.set_cached_food(search_query, [], ttl_seconds=900)
                return {
                    "status": "error",
                    "message": "recognition_failed",
                }  # [cite: 90-91]

            # Кешуємо успішні запити на стандартні 24 години
            if not is_complex:
                await FoodCache.set_cached_food(search_query, items)

        # 5. Делегування збереження в Repository
        return await MealRepository.save_parsed_items(user_telegram_id, items, session)

    async def process_voice_log(
        self,
        voice_bytes: bytes,
        user_telegram_id: int,
        session: AsyncSession,
        user_language: str,
    ) -> dict:
        transcribed_text = await transcribe_voice(voice_bytes, user_language)
        if not transcribed_text:
            return {"status": "error", "message": "voice_recognition_failed"}

        result = await self.process_text_log(
            transcribed_text, user_telegram_id, session, user_language
        )
        result["transcribed_text"] = transcribed_text
        return result

    async def process_image_log(
        self,
        image_bytes: bytes,
        user_telegram_id: int,
        session: AsyncSession,
        user_language: str,
    ) -> dict:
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

        return await MealRepository.save_parsed_items(user_telegram_id, items, session)

    def _apply_parsed_amounts(self, items: list, parsed_data: dict | None) -> None:
        """Оновлює кількість та одиниці виміру для закешованих ітемів [cite: 87-90]."""
        if not parsed_data:
            for item in items:
                item["amount"] = 100.0
                item["unit"] = "г"
                item["grams_per_unit"] = 1.0
            return

        for item in items:
            item["amount"] = parsed_data["amount"]
            item["unit"] = parsed_data["unit"]

            # Захист від занадто малої ваги для штучних продуктів [cite: 88-89]
            if (
                parsed_data["unit"] == "шт"
                and float(item.get("grams_per_unit", 1.0)) <= 1.0
            ):
                item["grams_per_unit"] = 100.0

    def _convert_db_to_item(self, db_product, parsed_data: dict | None) -> dict:
        """Перетворює модель SQLAlchemy Product у стандартизований словник [cite: 96-99]."""
        amount = parsed_data["amount"] if parsed_data else 100.0
        unit = parsed_data["unit"] if parsed_data else "г"

        # Визначаємо вагу одиниці [cite: 93-94]
        grams_per_unit = 1.0
        if unit != "г":
            grams_per_unit = getattr(db_product, "default_weight", 100.0)

        return {
            "name": db_product.name,
            "brand": db_product.brand,
            "calories_per_100g": db_product.calories_per_100g,
            "protein_per_100g": db_product.protein_per_100g,
            "fat_per_100g": db_product.fat_per_100g,
            "carbs_per_100g": db_product.carbs_per_100g,
            "barcode": db_product.barcode,
            "amount": amount,
            "unit": unit,
            "grams_per_unit": grams_per_unit,
            "source": "local_db",
        }

    async def save_custom_weight_meal(
        self, user_telegram_id: int, product: dict, weight: float, session: AsyncSession
    ) -> dict:
        return await MealRepository.save_custom_weight_meal(
            user_telegram_id, product, weight, session
        )

    async def update_meal_item_weight(
        self, item_id: int, new_weight: float, session: AsyncSession
    ) -> dict:
        return await MealRepository.update_item_weight(item_id, new_weight, session)
