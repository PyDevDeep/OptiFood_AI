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
    locale = payload.get("user_language") or settings.DEFAULT_LOCALE

    # 1. Створюємо ізольований контекст для поточної асинхронної таски
    i18n_ctx = I18nContext(
        locale=locale, core=settings.i18n_core, manager=cast(Any, None), data={}
    )
    # 2. Встановлюємо його в ContextVar
    token = I18nContext.set_current(i18n_ctx)

    try:
        _get = i18n_ctx.get

        # Видаляємо статус-повідомлення лише для подій, які надсилають НОВЕ повідомлення.
        # item_replaced та item_replace_failed редагують картку in-place — їх тут немає.
        if event in ("barcode_found", "meal_saved") and message_id:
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

            # 🟢 ВІДНОВЛЕНО: Твій логер для воркера
            logger.error(
                f"WORKER ERROR: code='{error_code}' | user={user_id} | payload={payload}"
            )

            try:
                error_msg = _get(f"error-{error_code}", locale=locale)

                # Захист від повернення сирого ключа замість перекладу
                if error_msg == f"error-{error_code}":
                    # 🟢 ВІДНОВЛЕНО: Твій логер для відсутніх ключів
                    logger.warning(f"⚠️ Missing translation key for error-{error_code}")
                    error_msg = _get("error-internal-error", locale=locale)

            except Exception as e:
                logger.warning(
                    f"⚠️ Exception fetching translation for error-{error_code}: {e}"
                )
                error_msg = _get("error-unknown", locale=locale)

            # Оновлюємо статус-повідомлення in-place
            if message_id:
                try:
                    await bot.edit_message_text(
                        text=error_msg, chat_id=chat_id, message_id=message_id
                    )
                except Exception:
                    await bot.send_message(chat_id, error_msg)
            else:
                await bot.send_message(chat_id, error_msg)

        elif event == "barcode_found":
            product_info = payload["product"]
            product_dict = product_info

            state_key = StorageKey(
                bot_id=bot.id,
                chat_id=chat_id,
                user_id=chat_id,  # КРИТИЧНО: Telegram ID, не внутрішній ID з БД
                destiny="default",
            )

            await storage.set_state(
                key=state_key,
                state=FoodLogState.waiting_for_weight,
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

            keyboard = get_weight_keyboard(
                default_weight=default_w, _get=_get, locale=locale
            )
            await bot.send_message(chat_id, text, reply_markup=keyboard)

        elif event == "meal_saved":
            from app.schemas.food import MealResponseDTO

            meal_dto = MealResponseDTO.model_validate(payload["result"])
            text, keyboard = UIBuilder.build_success_meal_response(
                meal_dto, _get, locale
            )
            await bot.send_message(chat_id, text, reply_markup=keyboard)

        elif event == "item_replaced":
            from app.schemas.food import MealResponseDTO

            meal_dto = MealResponseDTO.model_validate(payload["result"])
            text, keyboard = UIBuilder.build_updated_meal_response(
                meal_dto, _get, locale
            )
            if message_id:
                await bot.edit_message_text(
                    text=text,
                    chat_id=chat_id,
                    message_id=message_id,
                    reply_markup=keyboard,
                )
            else:
                await bot.send_message(chat_id, text, reply_markup=keyboard)

        elif event == "item_replace_failed":
            from app.schemas.food import MealResponseDTO

            error_code = payload.get("error_code", "internal_error")

            # 🟢 ДОДАНО ЛОГЕР: Щоб ти бачив помилки саме під час заміни продукту
            logger.error(
                f"❌ ITEM REPLACE ERROR: code='{error_code}' | user={user_id} | payload={payload}"
            )

            try:
                error_msg = _get(f"error-{error_code}", locale=locale)

                if error_msg == f"error-{error_code}":
                    logger.warning(f"⚠️ Missing translation key for error-{error_code}")
                    error_msg = _get("error-replace-failed", locale=locale)

            except Exception as e:
                logger.warning(
                    f"⚠️ Exception fetching translation for error-{error_code}: {e}"
                )
                error_msg = _get("error-replace-failed", locale=locale)

            original_meal = payload.get("original_meal")

            if message_id and original_meal:
                meal_dto = MealResponseDTO.model_validate(original_meal)
                original_text, original_keyboard = (
                    UIBuilder.build_updated_meal_response(meal_dto, _get, locale)
                )
                # Якщо хочеш зробити ідеально, додаємо новий ключ 'error-with-context' у ftl,
                # але поки що принаймні забираємо хардкодний хрестик.
                await bot.edit_message_text(
                    text=f"{error_msg}\n\n{original_text}",
                    chat_id=chat_id,
                    message_id=message_id,
                    reply_markup=original_keyboard,
                )
            elif message_id:
                await bot.edit_message_text(
                    text=error_msg,
                    chat_id=chat_id,
                    message_id=message_id,
                )
            else:
                await bot.send_message(chat_id, error_msg)

    except Exception as e:
        logger.error(f"Failed to route pubsub message: {e}", exc_info=True)
    finally:
        # КРИТИЧНО: Очищаємо контекст, щоб уникнути витоків пам'яті
        I18nContext.reset_current(token)
