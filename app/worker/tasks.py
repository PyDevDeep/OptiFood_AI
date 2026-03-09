import asyncio
import logging
from datetime import timedelta

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.redis import RedisStorage
from celery import shared_task
from redis.asyncio import Redis

from app.bot.keyboards.inline import get_edit_meal_keyboard, get_weight_keyboard
from app.bot.states.food import FoodLogState
from app.config import settings
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.database.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)


async def _format_meal_response(
    result: dict, locale: str, title_prefix: str = ""
) -> str:
    """Уніфікована функція для створення тексту відповіді про прийом їжі."""
    header = settings.i18n_core.get("meal-saved", locale=locale, prefix=title_prefix)
    response_text = f"{header}\n\n"

    for item in result.get("items", []):
        item_text = settings.i18n_core.get(
            "meal-item-row",
            locale=locale,
            name=item["name"],
            weight=item["weight"],
            cal=item["cal"],
            prot=item["prot"],
            fat=item["fat"],
            carb=item["carb"],
        )
        response_text += f"{item_text}\n"

    footer = settings.i18n_core.get(
        "total-per-meal", locale=locale, cals=result.get("total_calories", 0)
    )
    response_text += f"\n{footer}"
    return response_text


# ==========================================
# АСИНХРОННЕ ЯДРО ТАСОК
# ==========================================


async def _process_food_text_async(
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


async def _process_food_voice_async(
    voice_bytes: bytes, user_telegram_id: int, user_language: str
) -> dict:
    """Сліпий воркер для голосу. Тільки AI та БД."""
    try:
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
        logger.error(f"Voice task error: {e}")
        return {"status": "error", "message": "internal_error"}


async def _process_food_image_async(
    image_bytes: bytes, user_telegram_id: int, user_language: str
) -> dict:
    """Сліпий воркер для фото. Обробляє Vision та штрих-коди."""
    try:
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


# ==========================================
# СИНХРОННІ ОБГОРТКИ CELERY (БЕЗ ctx)
# ==========================================

# Глобальна змінна на рівні worker-процесу
_worker_loop = None


def run_async(coro):
    """
    Менеджер Event Loop для Celery-воркера.
    Зберігає єдиний цикл подій для процесу, запобігаючи краху глобальних пулів (Redis, AsyncPG).
    """
    global _worker_loop
    if _worker_loop is None or _worker_loop.is_closed():
        _worker_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_worker_loop)
    return _worker_loop.run_until_complete(coro)


@shared_task(name="process_food_text_task")
def process_food_text_task(
    text: str, user_telegram_id: int, user_language: str
) -> dict:
    """Сліпий воркер. Тільки дані."""
    return run_async(_process_food_text_async(text, user_telegram_id, user_language))


@shared_task(name="process_food_voice_task")
def process_food_voice_task(
    voice_bytes: bytes, user_telegram_id: int, user_language: str
) -> dict:
    """Celery-воркер для обробки аудіо."""
    return run_async(
        _process_food_voice_async(voice_bytes, user_telegram_id, user_language)
    )


@shared_task(name="process_food_image_task")
def process_food_image_task(
    image_bytes: bytes, user_telegram_id: int, user_language: str
) -> dict:
    """Celery-воркер для обробки зображень."""
    return run_async(
        _process_food_image_async(image_bytes, user_telegram_id, user_language)
    )
