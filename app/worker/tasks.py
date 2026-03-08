import io
import logging
from datetime import timedelta

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.redis import RedisStorage
from arq.connections import RedisSettings
from redis.asyncio import Redis

from app.bot.keyboards.inline import get_edit_meal_keyboard, get_weight_keyboard
from app.bot.states.food import FoodLogState
from app.config import i18n_core, settings
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.infrastructure.database.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

bot = Bot(
    token=settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)


async def _format_meal_response(
    result: dict, locale: str, title_prefix: str = ""
) -> str:
    """Уніфікована функція для створення тексту відповіді про прийом їжі."""
    header = i18n_core.get("meal-saved", locale=locale, prefix=title_prefix)
    response_text = f"{header}\n\n"

    for item in result["items"]:
        # Використовуємо локалізацію для кожного окремого продукту в списку
        item_text = i18n_core.get(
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

    footer = i18n_core.get(
        "total-per-meal", locale=locale, cals=result["total_calories"]
    )
    response_text += f"\n{footer}"
    return response_text


async def process_food_text_task(
    ctx,
    text: str,
    user_telegram_id: int,
    chat_id: int,
    status_msg_id: int,
    user_language: str,
):
    bot = Bot(
        token=settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    try:
        async with AsyncSessionLocal() as session:
            # 1. AI отримує дані (БЕЗ SESSION)
            items = await FoodOrchestrator.process_text_log(text, user_language)

            if not items:
                err_text = i18n_core.get("error-recognition", locale=user_language)
                await bot.send_message(chat_id, err_text)
                return

            # 2. NutritionService зберігає їх у БД (З SESSION)
            from app.core.services.nutrition_service import NutritionService

            result = await NutritionService.process_and_save_meal(
                user_telegram_id, items, session
            )

            if result.get("status") == "success":
                added_items_for_kb = [
                    {"id": item["id"], "name": item["name"]} for item in result["items"]
                ]
                response_text = await _format_meal_response(
                    result, locale=user_language
                )

                await bot.send_message(
                    chat_id=chat_id,
                    text=response_text,
                    reply_markup=get_edit_meal_keyboard(
                        added_items_for_kb, locale=user_language
                    ),
                )
            else:
                err_text = i18n_core.get("error-recognition", locale=user_language)
                await bot.send_message(chat_id, err_text)
    except Exception as e:
        logger.error(f"Помилка у фоновій задачі (текст): {e}")
        await bot.send_message(
            chat_id, i18n_core.get("error-internal-text", locale=user_language)
        )
    finally:
        await bot.delete_message(chat_id, status_msg_id)
        await bot.session.close()


async def process_food_voice_task(
    ctx, voice_bytes: bytes, user_telegram_id: int, chat_id: int, user_language: str
):
    """Обробка голосового повідомлення. Жодного прокидання сесії в AI-шар."""
    try:
        # 1. AI отримує дані (БЕЗ SESSION)
        result = await FoodOrchestrator.process_voice_log(voice_bytes, user_language)

        if result.get("status") != "success" or not result.get("items"):
            # Тут має бути твій імпорт локалізації, залишаю як у тебе було
            err_text = i18n_core.get("error-recognition", locale=user_language)
            await bot.send_message(chat_id, err_text)
            return

        items = result["items"]
        transcribed_text = result.get("transcribed_text", "")

        async with AsyncSessionLocal() as session:
            # 2. NutritionService зберігає розраховані дані в БД (З SESSION)
            from app.core.services.nutrition_service import NutritionService

            save_result = await NutritionService.process_and_save_meal(
                user_telegram_id, items, session
            )

        if save_result.get("status") == "success":
            # Твоя стара логіка UI-відповіді (хоча її теж треба буде винести з часом)
            meal_id = save_result["meal_id"]
            formatted_response = await _format_meal_response(save_result, user_language)
            success_text = f"🗣 <i>{transcribed_text}</i>\n\n" + formatted_response
            keyboard = get_edit_meal_keyboard(meal_id, user_language)
            await bot.send_message(chat_id, success_text, reply_markup=keyboard)
        else:
            await bot.send_message(
                chat_id, i18n_core.get("error-db-save", locale=user_language)
            )

    except Exception as e:
        logger.error(f"Voice task error: {e}", exc_info=True)
        await bot.send_message(
            chat_id, i18n_core.get("error-internal", locale=user_language)
        )


async def process_food_image_task(
    ctx, image_bytes: bytes, user_telegram_id: int, chat_id: int, user_language: str
):
    """Обробка фото та штрихкодів. Розділення логіки розпізнавання та збереження."""
    try:
        # 1. AI / Barcode отримує дані (БЕЗ SESSION)
        result = await FoodOrchestrator.process_image_log(image_bytes, user_language)

        items_to_save = []
        if result.get("status") == "barcode_found":
            # Загортаємо один продукт у список для масового збереження
            items_to_save = [result["product"]]
        elif result.get("status") == "success" and result.get("items"):
            items_to_save = result["items"]
        else:
            err_text = i18n_core.get("error-recognition-image", locale=user_language)
            await bot.send_message(chat_id, err_text)
            return

        async with AsyncSessionLocal() as session:
            # 2. NutritionService зберігає масив даних (З SESSION)
            from app.core.services.nutrition_service import NutritionService

            save_result = await NutritionService.process_and_save_meal(
                user_telegram_id, items_to_save, session
            )

        if save_result.get("status") == "success":
            meal_id = save_result["meal_id"]
            success_text = await _format_meal_response(save_result, user_language)
            keyboard = get_edit_meal_keyboard(meal_id, user_language)
            await bot.send_message(chat_id, success_text, reply_markup=keyboard)
        else:
            await bot.send_message(
                chat_id, i18n_core.get("error-db-save", locale=user_language)
            )

    except Exception as e:
        logger.error(f"Image task error: {e}", exc_info=True)
        await bot.send_message(
            chat_id, i18n_core.get("error-internal", locale=user_language)
        )


class WorkerSettings:
    functions = [
        process_food_text_task,
        process_food_voice_task,
        process_food_image_task,
    ]
    redis_settings = RedisSettings(host=settings.REDIS_HOST, port=settings.REDIS_PORT)
