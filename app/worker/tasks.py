# app/worker/tasks.py
import logging

from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.redis import RedisStorage
from arq.connections import RedisSettings
from redis.asyncio import Redis

from app.bot.keyboards.inline import get_edit_meal_keyboard, get_weight_keyboard
from app.bot.states.food import FoodLogState
from app.config import settings
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.infrastructure.database.session import AsyncSessionLocal

logger = logging.getLogger(__name__)


async def process_food_text_task(
    ctx, text: str, user_telegram_id: int, chat_id: int, status_msg_id: int
):
    """Фонова задача для обробки текстового логу їжі."""
    # Ініціалізуємо бота всередині воркера для відправки результату
    bot = Bot(token=settings.TELEGRAM_BOT_TOKEN.get_secret_value())

    try:
        async with AsyncSessionLocal() as session:
            orchestrator = FoodOrchestrator()
            result = await orchestrator.process_text_log(
                text, user_telegram_id, session
            )

            if result.get("status") == "success":
                # Формуємо красиву відповідь з макросами
                response_text = "✅ <b>Записано у щоденник:</b>\n\n"
                added_items_for_kb = []

                for item in result["items"]:
                    added_items_for_kb.append({"id": item["id"], "name": item["name"]})
                    response_text += (
                        f"🍽 <b>{item['name']}</b> ({item['weight']}г)\n"
                        f"   🔥 {item['cal']} ккал | 🥩 {item['prot']}г | 🧈 {item['fat']}г | 🍞 {item['carb']}г\n"
                    )

                response_text += (
                    f"\n📊 <b>Разом за прийом:</b> {result['total_calories']} ккал"
                )

                # Відправляємо повідомлення з клавіатурою редагування
                await bot.send_message(
                    chat_id=chat_id,
                    text=response_text,
                    reply_markup=get_edit_meal_keyboard(added_items_for_kb),
                )
            else:
                await bot.send_message(
                    chat_id, "❌ Не вдалося розпізнати їжу. Спробуй описати інакше."
                )

    except Exception as e:
        logger.error(f"Помилка у фоновій задачі: {e}")
        await bot.send_message(chat_id, "❌ Виникла внутрішня помилка при обробці.")
    finally:
        # Обов'язково видаляємо повідомлення "Аналізую..."
        await bot.delete_message(chat_id, status_msg_id)
        await bot.session.close()


async def process_food_voice_task(
    ctx, voice_bytes: bytes, user_telegram_id: int, chat_id: int, status_msg_id: int
):
    """Фонова задача для обробки голосового логу їжі через Whisper."""
    bot = Bot(token=settings.TELEGRAM_BOT_TOKEN.get_secret_value())

    try:
        async with AsyncSessionLocal() as session:
            orchestrator = FoodOrchestrator()
            result = await orchestrator.process_voice_log(
                voice_bytes, user_telegram_id, session
            )

            if result.get("status") == "error":
                await bot.send_message(
                    chat_id, "❌ Не вдалося розпізнати голос або їжу. Спробуй ще раз."
                )
                return

            # Відправляємо текст, який розпізнав Whisper
            transcribed_text = result.get("transcribed_text", "")
            await bot.send_message(
                chat_id, f"🗣 <b>Ти сказав:</b> <i>«{transcribed_text}»</i>"
            )

            if result.get("status") == "success":
                # Формуємо красиву відповідь
                response_text = "✅ <b>Записано у щоденник (з голосу):</b>\n\n"
                added_items_for_kb = []

                for item in result["items"]:
                    added_items_for_kb.append({"id": item["id"], "name": item["name"]})
                    response_text += (
                        f"🍽 <b>{item['name']}</b> ({item['weight']}г)\n"
                        f"   🔥 {item['cal']} ккал | 🥩 {item['prot']}г | 🧈 {item['fat']}г | 🍞 {item['carb']}г\n"
                    )

                response_text += (
                    f"\n📊 <b>Разом за прийом:</b> {result['total_calories']} ккал"
                )

                await bot.send_message(
                    chat_id=chat_id,
                    text=response_text,
                    reply_markup=get_edit_meal_keyboard(added_items_for_kb),
                )
            else:
                await bot.send_message(
                    chat_id, "❌ Не вдалося знайти їжу у твоєму повідомленні."
                )

    except Exception as e:
        logger.error(f"Помилка у фоновій задачі (голос): {e}")
        await bot.send_message(
            chat_id, "❌ Виникла внутрішня помилка при обробці аудіо."
        )
    finally:
        await bot.delete_message(chat_id, status_msg_id)
        await bot.session.close()


async def process_food_image_task(
    ctx, image_bytes: bytes, user_telegram_id: int, chat_id: int, status_msg_id: int
):
    """Фонова задача для обробки фото (Штрих-коди + Vision)."""
    bot = Bot(token=settings.TELEGRAM_BOT_TOKEN.get_secret_value())

    # Підключаємося до Redis, щоб воркер міг змінювати стан FSM користувача
    redis_fsm = Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0)
    storage = RedisStorage(redis=redis_fsm)

    try:
        async with AsyncSessionLocal() as session:
            orchestrator = FoodOrchestrator()
            result = await orchestrator.process_image_log(
                image_bytes, user_telegram_id, session
            )

            # СЦЕНАРІЙ 1: Знайдено штрих-код
            if result.get("status") == "barcode_found":
                product_info = result["product"]

                # Ініціалізуємо FSMContext прямо з воркера!
                state = FSMContext(
                    storage=storage,
                    key=StorageKey(
                        bot_id=bot.id, chat_id=chat_id, user_id=user_telegram_id
                    ),
                )
                # Зберігаємо дані продукту і переводимо користувача у стан очікування ваги
                await state.update_data(product=product_info)
                await state.set_state(FoodLogState.waiting_for_weight)

                text = (
                    f"🍏 <b>{product_info['name']}</b> ({product_info['brand']})\n\n"
                    f"📊 <b>На 100г:</b>\n"
                    f"🔥 {product_info['calories_per_100g']} ккал | 🥩 {product_info['protein_per_100g']}г\n\n"
                    f"👇 <b>Обери вагу, яку ти з'їв:</b>"
                )
                await bot.send_message(
                    chat_id,
                    text,
                    reply_markup=get_weight_keyboard(
                        product_info.get("default_weight", 100.0)
                    ),
                )
                return

            # СЦЕНАРІЙ 2: Помилка
            if result.get("status") == "error":
                msg = result.get("message")
                if msg == "user_not_found":
                    await bot.send_message(
                        chat_id,
                        "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start.",
                    )
                elif msg == "barcode_not_found_in_db":
                    await bot.send_message(
                        chat_id,
                        f"🔍 <b>Штрих-код:</b> <code>{result.get('barcode', '')}</code>\nНе знайдено в базі.",
                    )
                else:
                    await bot.send_message(
                        chat_id, "❌ На жаль, я не зміг розпізнати їжу на цьому фото."
                    )
                return

            # СЦЕНАРІЙ 3: Успіх через Vision AI
            response_text = "✅ <b>Записано у щоденник (по фото):</b>\n\n"
            added_items_for_kb = []

            for item in result["items"]:
                added_items_for_kb.append({"id": item["id"], "name": item["name"]})
                response_text += (
                    f"🍽 <b>{item['name']}</b> ({item['weight']}г)\n"
                    f"   🔥 {item['cal']} ккал | 🥩 {item['prot']}г | 🧈 {item['fat']}г | 🍞 {item['carb']}г\n"
                )

            response_text += (
                f"\n📊 <b>Разом за прийом:</b> {result['total_calories']} ккал"
            )

            await bot.send_message(
                chat_id=chat_id,
                text=response_text,
                reply_markup=get_edit_meal_keyboard(added_items_for_kb),
            )

    except Exception as e:
        logger.error(f"Помилка у фоновій задачі (фото): {e}")
        await bot.send_message(
            chat_id, "❌ Виникла внутрішня помилка при обробці фото."
        )
    finally:
        await bot.delete_message(chat_id, status_msg_id)
        await storage.close()
        await bot.session.close()


class WorkerSettings:
    """Налаштування для ARQ воркера."""

    # ДОДАНО process_food_voice_task у список функцій


functions = [process_food_text_task, process_food_voice_task, process_food_image_task]
redis_settings = RedisSettings(host=settings.REDIS_HOST, port=settings.REDIS_PORT)