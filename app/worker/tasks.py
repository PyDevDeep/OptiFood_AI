import asyncio
import logging

from app.config import settings
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.database.session import AsyncSessionLocal
from app.worker.broker import broker

logger = logging.getLogger(__name__)

# ==========================================
# АСИНХРОННЕ ЯДРО ТАСОК
# ==========================================


@broker.task(task_name="process_food_text_task")
async def process_food_text_task(
    text: str, user_telegram_id: int, user_language: str
) -> dict:
    """Жодного Telegram, жодної мови, жодного HTML."""
    try:
        recognition_result = await FoodOrchestrator.process_text_log(
            text, user_language=user_language
        )

        if isinstance(recognition_result, dict):
            if recognition_result.get("status") == "error":
                return recognition_result
            items = recognition_result.get("items", [])
        else:
            items = recognition_result

        async with AsyncSessionLocal() as session:
            return await NutritionService.process_and_save_meal(
                user_telegram_id, items, session
            )

    except Exception as e:
        logger.error(f"Text task error: {e}")
        return {"status": "error", "message": "internal_error"}


@broker.task(task_name="process_food_voice_task")
async def process_food_voice_task(
    file_path: str, user_telegram_id: int, user_language: str
) -> dict:
    """Сліпий воркер для голосу. Тільки AI та БД."""
    # 1. Читаємо файл зі спільного тому
    try:
        voice_bytes = await MediaService.get_file_bytes(file_path)
        
        # 2. Обробляємо як і раніше
        voice_result = await FoodOrchestrator.process_voice_log(
            voice_bytes, user_language=user_language
        )

        if voice_result.get("status") == "error":
            return voice_result

        items = voice_result.get("items", [])

        async with AsyncSessionLocal() as session:
            result = await NutritionService.process_and_save_meal(
                user_telegram_id, items, session
            )

        if result.get("status") == "success":
            result["transcribed_text"] = voice_result.get("transcribed_text", "")
            result["source"] = "voice"

        return result

    except Exception as e:
        logger.error(f"Image task error: {e}")
        return {"status": "error", "message": "internal_error"}
    finally:
        # 3. ОБОВ'ЯЗКОВО: Прибираємо за собою, щоб не забити диск!
        MediaService.delete_file(file_path)


@broker.task(task_name="process_food_image_task")
async def process_food_image_task(
    file_path: str, user_telegram_id: int, user_language: str
) -> dict:
    try:
        # 1. Читаємо файл зі спільного тому
        image_bytes = await MediaService.get_file_bytes(file_path)

        # 2. Обробляємо як і раніше
        vision_result = await FoodOrchestrator.process_image_log(
            image_bytes, user_language=user_language
        )

        if vision_result.get("status") in ["error", "barcode_found"]:
            return vision_result

        items = vision_result.get("items", [])

        async with AsyncSessionLocal() as session:
            result = await NutritionService.process_and_save_meal(
                user_telegram_id, items, session
            )

        if result.get("status") == "success":
            result["source"] = "image"

        return result

    except Exception as e:
        logger.error(f"Image task error: {e}")
        return {"status": "error", "message": "internal_error"}
    finally:
        # 3. ОБОВ'ЯЗКОВО: Прибираємо за собою, щоб не забити диск!
        MediaService.delete_file(file_path)
