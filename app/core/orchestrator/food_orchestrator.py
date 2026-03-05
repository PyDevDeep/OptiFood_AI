from sqlalchemy.ext.asyncio import AsyncSession

from app.core.skills.barcode import detect_barcode
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.voice import transcribe_voice
from app.infrastructure.database.repositories.meal_repository import MealRepository


class FoodOrchestrator:
    """
    Центральний вузол (роутер) для обробки запитів на логування їжі.
    Керує пайплайном: викликає потрібний AI-скіл -> передає результат у Repository для збереження.
    """

    async def process_text_log(
        self, text: str, user_telegram_id: int, session: AsyncSession
    ) -> dict:
        items = await analyze_food_text(text)
        if not items:
            return {"status": "error", "message": "recognition_failed"}

        # Передаємо збереження в шар даних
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
