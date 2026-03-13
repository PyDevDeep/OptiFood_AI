import logging

from app.worker.broker import broker
from app.worker.tasks import (
    process_food_image_task,
    process_food_text_task,
    process_food_voice_task,
)

logger = logging.getLogger(__name__)


class TaskService:
    """
    Ізольований фасад для роботи з фоновими чергами.
    """

    @staticmethod
    async def submit_image_task(file_path: str, user_id: int, language: str,chat_id: int, message_id: int) -> str:
        task = await process_food_image_task.kiq(file_path, user_id, language, chat_id, message_id)
        return task.task_id

    @staticmethod
    async def submit_text_task(text: str, user_id: int, language: str,chat_id: int, message_id: int) -> str:
        task = await process_food_text_task.kiq(text, user_id, language, chat_id, message_id)
        return task.task_id

    @staticmethod
    async def submit_voice_task(file_path: str, user_id: int, language: str,chat_id: int, message_id: int) -> str:
        task = await process_food_voice_task.kiq(file_path, user_id, language, chat_id, message_id)
        return task.task_id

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
