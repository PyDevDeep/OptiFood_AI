import asyncio
import logging
from celery import shared_task

from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.database.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

# ==========================================
# 1. АСИНХРОННЕ ЯДРО (БІЗНЕС-ЛОГІКА)
# ==========================================

async def _process_food_text_async(text: str, user_telegram_id: int, user_language: str) -> dict:
    try:
        # Етап 1: Розпізнавання через AI/Кеш (без БД)
        items = await FoodOrchestrator.process_text_log(text, user_language)
        if not items:
            return {"status": "error", "message": "recognition_failed"}

        # Етап 2: Математика та збереження (із БД)
        async with AsyncSessionLocal() as session:
            return await NutritionService.process_and_save_meal(user_telegram_id, items, session)
            
    except Exception as e:
        logger.error(f"Text task error: {e}", exc_info=True)
        return {"status": "error", "message": "internal_error"}

async def _process_food_image_async(image_bytes: bytes, user_telegram_id: int, user_language: str) -> dict:
    try:
        vision_result = await FoodOrchestrator.process_image_log(image_bytes, user_language)
        if vision_result.get("status") != "success":
            return vision_result

        async with AsyncSessionLocal() as session:
            return await NutritionService.process_and_save_meal(user_telegram_id, vision_result["items"], session)
            
    except Exception as e:
        logger.error(f"Image task error: {e}", exc_info=True)
        return {"status": "error", "message": "internal_error"}

async def _process_food_voice_async(voice_bytes: bytes, user_telegram_id: int, user_language: str) -> dict:
    try:
        voice_result = await FoodOrchestrator.process_voice_log(voice_bytes, user_language)
        if voice_result.get("status") != "success":
            return voice_result

        async with AsyncSessionLocal() as session:
            result = await NutritionService.process_and_save_meal(user_telegram_id, voice_result["items"], session)
            result["transcribed_text"] = voice_result.get("transcribed_text")
            return result
            
    except Exception as e:
        logger.error(f"Voice task error: {e}", exc_info=True)
        return {"status": "error", "message": "internal_error"}


# ==========================================
# 2. СИНХРОННІ ОБГОРТКИ ДЛЯ CELERY
# ==========================================

@shared_task(name="process_food_text_task")
def process_food_text_task(text: str, user_telegram_id: int, user_language: str) -> dict:
    """Точка входу для Celery. Обробляє текстові запити."""
    return asyncio.run(_process_food_text_async(text, user_telegram_id, user_language))

@shared_task(name="process_food_image_task")
def process_food_image_task(image_bytes: bytes, user_telegram_id: int, user_language: str) -> dict:
    """Точка входу для Celery. Обробляє фотографії їжі."""
    return asyncio.run(_process_food_image_async(image_bytes, user_telegram_id, user_language))

@shared_task(name="process_food_voice_task")
def process_food_voice_task(voice_bytes: bytes, user_telegram_id: int, user_language: str) -> dict:
    """Точка входу для Celery. Обробляє голосові повідомлення."""
    return asyncio.run(_process_food_voice_async(voice_bytes, user_telegram_id, user_language))