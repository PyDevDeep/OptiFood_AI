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
from app.config import i18n_core, settings
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.database.session import AsyncSessionLocal

logger = logging.getLogger(__name__)


async def _format_meal_response(
    result: dict, locale: str, title_prefix: str = ""
) -> str:
    """Уніфікована функція для створення тексту відповіді про прийом їжі."""
    header = i18n_core.get("meal-saved", locale=locale, prefix=title_prefix)
    response_text = f"{header}\n\n"

    for item in result.get("items", []):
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
        "total-per-meal", locale=locale, cals=result.get("total_calories", 0)
    )
    response_text += f"\n{footer}"
    return response_text


# ==========================================
# АСИНХРОННЕ ЯДРО ТАСОК
# ==========================================


async def _process_food_text_async(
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
        # 1. AI отримує дані (БЕЗ SESSION)
        recognition_result = await FoodOrchestrator.process_text_log(
            text, user_language
        )

        # Жорстке звуження типів (Type Narrowing) для Pylance
        if isinstance(recognition_result, dict):
            err_text = i18n_core.get("error-recognition", locale=user_language)
            await bot.send_message(chat_id, err_text)
            return

        # Після return аналізатор гарантовано знає, що items - це list
        items: list = recognition_result

        # 2. NutritionService зберігає їх у БД (З SESSION)
        async with AsyncSessionLocal() as session:
            result = await NutritionService.process_and_save_meal(
                user_telegram_id, items, session
            )

        if result.get("status") == "success":
            added_items_for_kb = [
                {"id": item["id"], "name": item["name"]} for item in result["items"]
            ]
            response_text = await _format_meal_response(result, locale=user_language)

            await bot.send_message(
                chat_id=chat_id,
                text=response_text,
                reply_markup=get_edit_meal_keyboard(
                    added_items_for_kb, locale=user_language
                ),
            )
        else:
            err_text = i18n_core.get("error-user-not-found", locale=user_language)
            await bot.send_message(chat_id, err_text)

    except Exception as e:
        logger.error(f"Помилка у фоновій задачі (текст): {e}")
        await bot.send_message(
            chat_id, i18n_core.get("error-internal-text", locale=user_language)
        )
    finally:
        await bot.delete_message(chat_id, status_msg_id)
        await bot.session.close()


async def _process_food_voice_async(
    voice_bytes: bytes,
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
        voice_result = await FoodOrchestrator.process_voice_log(
            voice_bytes, user_language
        )

        if voice_result.get("status") == "error":
            err_text = i18n_core.get("error-recognition", locale=user_language)
            await bot.send_message(chat_id, err_text)
            return

        transcribed_text = voice_result.get("transcribed_text", "")
        transcribed_msg = i18n_core.get(
            "voice-transcribed", locale=user_language, text=transcribed_text
        )
        await bot.send_message(chat_id, transcribed_msg)

        items = voice_result.get("items", [])

        async with AsyncSessionLocal() as session:
            result = await NutritionService.process_and_save_meal(
                user_telegram_id, items, session
            )

        if result.get("status") == "success":
            added_items_for_kb = [
                {"id": item["id"], "name": item["name"]} for item in result["items"]
            ]
            prefix = i18n_core.get(
                "from-voice", locale=user_language, default="з голосу"
            )
            response_text = await _format_meal_response(
                result, locale=user_language, title_prefix=prefix
            )

            await bot.send_message(
                chat_id=chat_id,
                text=response_text,
                reply_markup=get_edit_meal_keyboard(
                    added_items_for_kb, locale=user_language
                ),
            )
    except Exception as e:
        logger.error(f"Помилка у фоновій задачі (голос): {e}")
        await bot.send_message(
            chat_id, i18n_core.get("error-internal-voice", locale=user_language)
        )
    finally:
        await bot.delete_message(chat_id, status_msg_id)
        await bot.session.close()


async def _process_food_image_async(
    image_bytes: bytes,
    user_telegram_id: int,
    chat_id: int,
    status_msg_id: int,
    user_language: str,
):
    bot = Bot(
        token=settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    redis_fsm = Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0)
    storage = RedisStorage(
        redis=redis_fsm, state_ttl=timedelta(hours=2), data_ttl=timedelta(hours=2)
    )

    try:
        vision_result = await FoodOrchestrator.process_image_log(
            image_bytes, user_language
        )

        if vision_result.get("status") == "barcode_found":
            product_info = vision_result["product"]
            state = FSMContext(
                storage=storage,
                key=StorageKey(
                    bot_id=bot.id, chat_id=chat_id, user_id=user_telegram_id
                ),
            )
            await state.update_data(product=product_info)
            await state.set_state(FoodLogState.waiting_for_weight)

            text = i18n_core.get(
                "barcode-found",
                locale=user_language,
                name=product_info["name"],
                brand=product_info.get("brand", "AI"),
                cal=product_info["calories_per_100g"],
                prot=product_info["protein_per_100g"],
            )

            await bot.send_message(
                chat_id,
                text,
                reply_markup=get_weight_keyboard(
                    product_info.get("default_weight", 100.0), locale=user_language
                ),
            )
            return

        if vision_result.get("status") == "success":
            items = vision_result.get("items", [])
            async with AsyncSessionLocal() as session:
                result = await NutritionService.process_and_save_meal(
                    user_telegram_id, items, session
                )

            if result.get("status") == "success":
                added_items_for_kb = [
                    {"id": item["id"], "name": item["name"]} for item in result["items"]
                ]
                prefix = i18n_core.get(
                    "from-photo", locale=user_language, default="по фото"
                )
                response_text = await _format_meal_response(
                    result, locale=user_language, title_prefix=prefix
                )

                await bot.send_message(
                    chat_id=chat_id,
                    text=response_text,
                    reply_markup=get_edit_meal_keyboard(
                        added_items_for_kb, locale=user_language
                    ),
                )
        else:
            msg = vision_result.get("message")
            err_text = i18n_core.get("error-recognition", locale=user_language)

            if msg == "barcode_not_found_in_db":
                err_text = i18n_core.get(
                    "error-barcode-not-found",
                    locale=user_language,
                    barcode=vision_result.get("barcode", ""),
                )

            await bot.send_message(chat_id, err_text)

    except Exception as e:
        logger.error(f"Помилка у фоновій задачі (фото): {e}")
        await bot.send_message(
            chat_id, i18n_core.get("error-internal-image", locale=user_language)
        )
    finally:
        await bot.delete_message(chat_id, status_msg_id)
        await storage.close()
        await bot.session.close()


# ==========================================
# СИНХРОННІ ОБГОРТКИ CELERY (БЕЗ ctx)
# ==========================================


@shared_task(name="process_food_text_task")
def process_food_text_task(
    text: str,
    user_telegram_id: int,
    chat_id: int,
    status_msg_id: int,
    user_language: str,
):
    """Celery-воркер для обробки тексту."""
    return asyncio.run(
        _process_food_text_async(
            text, user_telegram_id, chat_id, status_msg_id, user_language
        )
    )


@shared_task(name="process_food_voice_task")
def process_food_voice_task(
    voice_bytes: bytes,
    user_telegram_id: int,
    chat_id: int,
    status_msg_id: int,
    user_language: str,
):
    """Celery-воркер для обробки аудіо."""
    return asyncio.run(
        _process_food_voice_async(
            voice_bytes, user_telegram_id, chat_id, status_msg_id, user_language
        )
    )


@shared_task(name="process_food_image_task")
def process_food_image_task(
    image_bytes: bytes,
    user_telegram_id: int,
    chat_id: int,
    status_msg_id: int,
    user_language: str,
):
    """Celery-воркер для обробки зображень."""
    return asyncio.run(
        _process_food_image_async(
            image_bytes, user_telegram_id, chat_id, status_msg_id, user_language
        )
    )
