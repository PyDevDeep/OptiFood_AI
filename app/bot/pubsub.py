import asyncio
import json
import logging
from typing import Any, cast

from aiogram import Bot
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.redis import RedisStorage
from aiogram_i18n import I18nContext
from aiogram_i18n.exceptions import KeyNotFoundError

from app.bot.keyboards.inline import get_weight_keyboard
from app.bot.states.food import FoodLogState
from app.config import settings
from app.infrastructure.cache.redis_client import redis_client
from app.utils.formatter import UIBuilder

logger = logging.getLogger(__name__)


async def listen_task_results(bot: Bot, storage: RedisStorage) -> None:
    """Фоновий процес для прослуховування Pub/Sub подій від воркера."""
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("task_results")
    logger.info("Started Redis Pub/Sub listener for 'task_results'")

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue

            try:
                payload = json.loads(message["data"])
                await _process_payload(payload, bot, storage)
            except Exception as e:
                logger.error(f"Failed to process pubsub message: {e}", exc_info=True)

    except asyncio.CancelledError:
        logger.info("Pub/Sub listener cancelled and shutting down.")
        await pubsub.unsubscribe("task_results")


async def _process_payload(payload: dict, bot: Bot, storage: RedisStorage) -> None:
    event = payload.get("event")
    chat_id = payload["chat_id"]
    message_id = payload.get("message_id")
    user_id = payload["user_id"]
    locale = payload.get("user_language") or "uk"

    # 1. Створюємо ізольований контекст для поточної асинхронної таски
    i18n_ctx = I18nContext(
        locale=locale, core=settings.i18n_core, manager=cast(Any, None), data={}
    )
    # 2. Встановлюємо його в ContextVar
    token = I18nContext.set_current(i18n_ctx)

    try:
        # i18n_ctx.get вже знає про поточну мову, нам не треба передавати locale=locale
        _get = i18n_ctx.get

        if event in ("barcode_found", "meal_saved", "error") and message_id:
            try:
                await bot.delete_message(chat_id, message_id)
            except Exception:
                pass

        if event == "voice_transcribed":
            await bot.send_message(
                chat_id, _get("voice-transcribed", locale=locale, text=payload["text"])
            )

        elif event == "error":
            error_code = payload.get("error_code", "internal_error")

            # 1. Логуємо як серйозний інцидент
            logger.error(
                f"❌ WORKER ERROR: code='{error_code}' | user={user_id} | payload={payload}"
            )

            # 2. Визначаємо повідомлення для юзера
            try:
                # Намагаємося отримати специфічну помилку (напр. error-recognition_failed)
                error_msg = _get(f"error-{error_code}", locale=locale)
            except (KeyNotFoundError, Exception):
                # Якщо ключа немає або сталася помилка — видаємо універсальний системний збій
                logger.warning(f"⚠️ Missing translation key for error-{error_code}")
                error_msg = _get("error-internal_error", locale=locale)

            await bot.send_message(chat_id, error_msg)

        elif event == "barcode_found":
            product_info = payload["product"]
            product_dict = product_info

            state_key = StorageKey(
                bot_id=bot.id,
                chat_id=chat_id,
                user_id=user_id,  # 3.x при обробці Message у приватному чаті створює StorageKey де chat_id = message.chat.id і user_id = message.from_user.id зафіксувати як борг.
                destiny="default",
            )

            await storage.set_state(
                key=state_key,
                state=FoodLogState.waiting_for_weight,  # ← FoodLog, не EditWeight
            )
            await storage.set_data(
                key=state_key,
                data={
                    "product": product_dict,
                    "target_msg_id": message_id,
                },
            )
            display_name = product_info.get("name") or _get("fallback-unknown-product")
            display_brand = product_info.get("brand") or _get("fallback-brand-ai")

            text = _get(
                "barcode-found",
                name=display_name,
                brand=display_brand,
                cal=product_info.get("calories_per_100g", 0.0),
                prot=product_info.get("protein_per_100g", 0.0),
                fat=product_info.get("fat_per_100g", 0.0),
                carb=product_info.get("carbs_per_100g", 0.0),
            )
            default_w = product_info.get("default_weight", 100.0)

            # Передаємо _get у клавіатуру
            keyboard = get_weight_keyboard(
                default_weight=default_w, _get=_get, locale=locale
            )
            await bot.send_message(chat_id, text, reply_markup=keyboard)

        elif event == "meal_saved":
            from app.schemas.food import MealResponseDTO

            # Відновлюємо жорсткий контракт із JSON-словника
            meal_dto = MealResponseDTO.model_validate(payload["result"])

            text, keyboard = UIBuilder.build_success_meal_response(
                meal_dto, _get, locale
            )
            await bot.send_message(chat_id, text, reply_markup=keyboard)

    except Exception as e:
        logger.error(f"Failed to route pubsub message: {e}", exc_info=True)
    finally:
        # 3. КРИТИЧНО: Очищаємо контекст, щоб уникнути витоків пам'яті
        I18nContext.reset_current(token)
