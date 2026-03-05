# app/worker/tasks.py
import logging

from aiogram import Bot
from arq.connections import RedisSettings

from app.bot.keyboards.inline import get_edit_meal_keyboard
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


class WorkerSettings:
    """Налаштування для ARQ воркера."""

    # Підключаємо наші задачі
    functions = [process_food_text_task]

    # Налаштування підключення до Redis (використовуємо хост з налаштувань)
    redis_settings = RedisSettings(host="localhost", port=6379)
