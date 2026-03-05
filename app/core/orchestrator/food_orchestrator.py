from sqlalchemy.ext.asyncio import AsyncSession

from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.pre_parser import FastPreParser
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.redis_client import FoodCache
from app.infrastructure.database.models import Product
from app.infrastructure.database.repositories.meal_repository import MealRepository


class FoodOrchestrator:
    """
    Центральний вузол (роутер) для обробки запитів на логування їжі.
    Керує пайплайном: викликає потрібний AI-скіл -> передає результат у Repository для збереження.
    """

    async def process_text_log(
        self, text: str, user_telegram_id: int, session: AsyncSession
    ) -> dict:
        # 1. Fast Pre-Parser (Regex) - намагаємось витягнути вагу локально
        parsed_data = FastPreParser.parse_simple_query(text)

        if parsed_data:
            food_name = parsed_data["food_name"]
            amount = parsed_data["amount"]

            # 2. Перевіряємо Redis кеш ЛИШЕ за очищеною назвою (напр. "курка")
            cached_items = await FoodCache.get_cached_food(food_name)

            if cached_items:
                # Використовуємо кеш + підставляємо нову вагу
                items = cached_items
                items[0]["amount"] = amount
                return await MealRepository.save_parsed_items(
                    user_telegram_id, items, session
                )

            # 3. Local DB Match - якщо в кеші немає, шукаємо в базі
            db_product = await MealRepository.find_product_by_name(food_name, session)

            if db_product:
                # ВАЖЛИВО: Визначаємо grams_per_unit. Якщо це "г", то 1.0. Якщо "шт", беремо з БД вагу однієї штуки
                grams_per_unit = (
                    1.0 if parsed_data["unit"] == "г" else db_product.default_weight
                )

                items = [
                    {
                        "name": db_product.name,
                        "brand": db_product.brand or "Local DB",
                        "barcode": db_product.barcode or f"loc_{db_product.id}",
                        "calories_per_100g": db_product.calories_per_100g,
                        "protein_per_100g": db_product.protein_per_100g,
                        "fat_per_100g": db_product.fat_per_100g,
                        "carbs_per_100g": db_product.carbs_per_100g,
                        "amount": amount,
                        "unit": parsed_data["unit"],
                        "grams_per_unit": grams_per_unit,
                        "source": "local_db",
                    }
                ]

                # Кешуємо (завжди беремо еталонні 100г для кешу, щоб уникнути конфліктів ваги)
                cache_ref = dict(items[0])
                cache_ref["amount"] = 100.0
                cache_ref["unit"] = "г"
                cache_ref["grams_per_unit"] = 1.0
                await FoodCache.set_cached_food(food_name, [cache_ref])

                return await MealRepository.save_parsed_items(
                    user_telegram_id, items, session
                )

        # 4. Full LLM Fallback - Якщо Regex не впорався, або продукту немає в БД/Кеші
        items = await analyze_food_text(text)

        if not items:
            return {"status": "error", "message": "recognition_failed"}

        # Якщо це був простий запит, але ми пішли в LLM (бо бази були пусті),
        # зберігаємо результат LLM у кеш за очищеною назвою для майбутніх запитів.
        if parsed_data and len(items) == 1:
            cache_ref = dict(items[0])
            cache_ref["amount"] = 100.0
            await FoodCache.set_cached_food(parsed_data["food_name"], [cache_ref])

        return await MealRepository.save_parsed_items(user_telegram_id, items, session)

    async def process_voice_log(
        self, voice_bytes: bytes, user_telegram_id: int, session: AsyncSession
    ) -> dict:
        transcribed_text = await transcribe_voice(voice_bytes)
        if not transcribed_text:
            return {"status": "error", "message": "voice_recognition_failed"}

        result = await self.process_text_log(
            transcribed_text, user_telegram_id, session
        )
        result["transcribed_text"] = transcribed_text
        return result

    async def process_image_log(
        self, image_bytes: bytes, user_telegram_id: int, session: AsyncSession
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
        items = await analyze_food_image(image_bytes)
        if not items:
            return {"status": "error", "message": "vision_recognition_failed"}

        return await MealRepository.save_parsed_items(user_telegram_id, items, session)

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
