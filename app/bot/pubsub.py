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

_RECONNECT_CAP_SEC = 60  # максимальна затримка між спробами реконекту


async def listen_task_results(bot: Bot, storage: RedisStorage) -> None:
    """
    Фоновий процес для прослуховування Pub/Sub подій від воркера.

    ФІКС: додано reconnect loop з exponential backoff.
    Оригінал: при розриві з'єднання генератор pubsub.listen() завершувався,
    таска мовчки виходила, бот переставав надсилати результати користувачам.
    Тепер: будь-який ConnectionError перехоплюється, логується і через
    backoff-затримку виконується нова спроба підключення.
    CancelledError завжди пробивається назовні — це сигнал штатного завершення.
    """
    backoff = 1

    while True:
        pubsub = redis_client.pubsub()
        try:
            await pubsub.subscribe("task_results")
            logger.info("Pub/Sub listener connected to 'task_results'.")
            backoff = 1  # скидаємо після успішного підключення

            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue

                try:
                    payload = json.loads(message["data"])
                    await _process_payload(payload, bot, storage)
                except Exception as e:
                    # Помилка обробки одного повідомлення не ламає весь listener
                    logger.error(
                        f"Failed to process pubsub message: {e}", exc_info=True
                    )

        except asyncio.CancelledError:
            # Штатне завершення — відписуємось і виходимо
            logger.info("Pub/Sub listener cancelled and shutting down.")
            try:
                await pubsub.unsubscribe("task_results")
            except Exception:
                pass
            return

        except Exception as e:
            logger.error(
                f"Pub/Sub connection lost: {e}. Reconnecting in {backoff}s...",
                exc_info=True,
            )
            try:
                await pubsub.unsubscribe("task_results")
            except Exception:
                pass

            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, _RECONNECT_CAP_SEC)


async def _process_payload(payload: dict, bot: Bot, storage: RedisStorage) -> None:
    event = payload.get("event")
    chat_id = payload["chat_id"]
    message_id = payload.get("message_id")
    user_id = payload["user_id"]
    locale = payload.get("user_language") or settings.DEFAULT_LOCALE

    i18n_ctx = I18nContext(
        locale=locale, core=settings.i18n_core, manager=cast(Any, None), data={}
    )
    token = I18nContext.set_current(i18n_ctx)

    try:
        _get = i18n_ctx.get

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

            logger.error(
                f"WORKER ERROR: code='{error_code}' | user={user_id} | payload={payload}"
            )

            try:
                error_msg = _get(f"error-{error_code}", locale=locale)
                if error_msg == f"error-{error_code}":
                    logger.warning(f"⚠️ Missing translation key for error-{error_code}")
                    error_msg = _get("error-internal-error", locale=locale)
            except Exception as e:
                logger.warning(
                    f"⚠️ Exception fetching translation for error-{error_code}: {e}"
                )
                error_msg = _get("error-unknown", locale=locale)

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

            state_key = StorageKey(
                bot_id=bot.id,
                chat_id=chat_id,
                user_id=chat_id,
                destiny="default",
            )

            await storage.set_state(
                key=state_key, state=FoodLogState.waiting_for_weight
            )
            await storage.set_data(
                key=state_key,
                data={"product": product_info, "target_msg_id": message_id},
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
            keyboard = get_weight_keyboard(
                default_weight=product_info.get("default_weight", 100.0),
                _get=_get,
                locale=locale,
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
                await bot.edit_message_text(
                    text=f"{error_msg}\n\n{original_text}",
                    chat_id=chat_id,
                    message_id=message_id,
                    reply_markup=original_keyboard,
                )
            elif message_id:
                await bot.edit_message_text(
                    text=error_msg, chat_id=chat_id, message_id=message_id
                )
            else:
                await bot.send_message(chat_id, error_msg)

    except Exception as e:
        logger.error(f"Failed to route pubsub message: {e}", exc_info=True)
    finally:
        I18nContext.reset_current(token)
