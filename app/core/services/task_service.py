import logging
from typing import cast

from taskiq import AsyncTaskiqDecoratedTask

from app.worker.broker import broker
from app.worker.tasks import (
    process_food_image_task,
    process_food_text_task,
    process_food_voice_task,
)

# Імпортуємо твою таску
logger = logging.getLogger(__name__)


class TaskService:
    """
    Ізольований фасад для роботи з фоновими чергами.
    """

    @classmethod
    async def submit_text_task(
        cls, text: str, user_id: int, language: str, chat_id: int, message_id: int
    ):
        # Локальний імпорт видалено. Використовуємо іменовані аргументи:
        await process_food_text_task.kiq(
            text=text,
            user_id=user_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    @classmethod
    async def submit_image_task(
        cls, file_path: str, user_id: int, language: str, chat_id: int, message_id: int
    ):
        await process_food_image_task.kiq(
            file_path=file_path,
            user_id=user_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    @classmethod
    async def submit_voice_task(
        cls, file_path: str, user_id: int, language: str, chat_id: int, message_id: int
    ):
        typed_task = cast(AsyncTaskiqDecoratedTask, process_food_voice_task)
        # Тепер Pylance бачить метод .kiq і буде перевіряти типи аргументів
        await typed_task.kiq(
            file_path=file_path,
            user_id=user_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    @staticmethod
    async def get_task_result(task_id: str) -> dict | None:
        """Повертає результат, якщо задача завершена, інакше None."""
        try:
            # 1. Безпечна перевірка готовності (не викидає винятків)
            is_ready = await broker.result_backend.is_result_ready(task_id)
            if not is_ready:
                return None

            # 2. Отримання результату (безпечно, бо ми знаємо, що він є)
            result = await broker.result_backend.get_result(task_id)

            # 3. Перевірка на помилки всередині самого воркера
            if result.is_err:
                logger.error(f"TaskIQ error in task {task_id}: {result.error}")
                return {"status": "error", "message": "internal_error"}

            # Явно вказуємо типізатору, що ми гарантуємо повернення словника
            # Runtime-броня від непередбачуваних результатів з воркера
            if isinstance(result.return_value, dict):
                return result.return_value

            logger.error(
                f"Task {task_id} returned non-dict value: {type(result.return_value)}"
            )
            return {"status": "error", "message": "internal_error"}

        except Exception as e:
            logger.error(f"Помилка при перевірці статусу TaskIQ: {e}")
            return None
