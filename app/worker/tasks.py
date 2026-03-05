# app/worker/tasks.py
import logging

from aiogram import Bot
from arq.connections import RedisSettings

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

            # Тут ми пізніше додамо логіку формування красивої відповіді (виклик хелпера)
            # Поки що просто повідомляємо про успіх
            if result.get("status") == "success":
                await bot.send_message(
                    chat_id, f"✅ Готово! Знайдено калорій: {result['total_calories']}"
                )
            else:
                await bot.send_message(chat_id, "❌ Не вдалося розпізнати їжу.")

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
