import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.pre_parser import FastPreParser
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
        self, text: str, user_telegram_id: int, session: AsyncSession
    ) -> dict:
        parsed_data = FastPreParser.parse_simple_query(text)

        # Визначаємо, що ми шукаємо в кеші/БД
        search_query = parsed_data["food_name"] if parsed_data else text.lower().strip()
        search_query = normalizer.normalize(search_query)

        # ДОДАНО: Визначаємо, чи це СКЛАДНИЙ запит (кілька продуктів)
        is_complex = len(re.findall(r"\d+(?:[.,]\d+)?", search_query)) > 1 or any(
            word in search_query for word in [" і ", " та ", ",", " з "]
        )

        items = None

        # Якщо запит ПРОСТИЙ, пробуємо знайти його безкоштовно (Кеш -> Локальна БД)
        if not is_complex:
            # 1. Шукаємо еталон у кеші
            cached_items = await FoodCache.get_cached_food(search_query)

            if cached_items:
                items = cached_items
                for item in items:
                    if parsed_data:
                        item["amount"] = parsed_data["amount"]
                        item["unit"] = parsed_data["unit"]

                        # ЗАХИСТ ВІД БАГУ З 6 ГРАМАМИ ОГІРКА:
                        # Якщо ми парсимо штуки, а кеш зберігав грами (grams_per_unit = 1.0),
                        # то ставимо дефолтну вагу 100г, щоб не множити на 1.
                        if (
                            parsed_data["unit"] == "шт"
                            and float(item.get("grams_per_unit", 1.0)) <= 1.0
                        ):
                            item["grams_per_unit"] = 100.0
                    else:
                        item["amount"] = 100.0
                        item["unit"] = "г"
                        item["grams_per_unit"] = 1.0

            # 2. Якщо в кеші порожньо, шукаємо в локальній БД (Level 2 AI Pipeline)
            if not items:
                db_product = await MealRepository.find_product_by_name(
                    search_query, session
                )

                if db_product:
                    # Якщо користувач вказав вагу (parsed_data є) - беремо її, інакше ставимо 100г
                    if parsed_data:
                        amount = parsed_data["amount"]
                        unit = parsed_data["unit"]
                        grams_per_unit = (
                            1.0
                            if unit == "г"
                            else getattr(db_product, "default_weight", 100.0)
                        )
                    else:
                        amount = 100.0
                        unit = "г"
                        grams_per_unit = 1.0

                    items = [
                        {
                            "name": db_product.name,
                            "brand": db_product.brand,
                            "calories_per_100g": db_product.calories_per_100g,
                            "protein_per_100g": db_product.protein_per_100g,
                            "fat_per_100g": db_product.fat_per_100g,
                            "carbs_per_100g": db_product.carbs_per_100g,
                            "amount": amount,
                            "unit": unit,
                            "grams_per_unit": grams_per_unit,
                            "source": "local_db",
                        }
                    ]

        # 3. Якщо запит СКЛАДНИЙ або локально нічого не знайшли - Full LLM
        if not items:
            items = await analyze_food_text(text)
            if not items:
                return {"status": "error", "message": "recognition_failed"}

            # Рятуємо кеш: кешуємо ТІЛЬКИ прості запити, щоб не засмічувати його
            if not is_complex:
                cache_items = []
                for it in items:
                    c_it = dict(it)
                    cache_items.append(c_it)
                await FoodCache.set_cached_food(search_query, cache_items)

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
