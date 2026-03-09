from typing import cast

from app.worker.broker import broker
from app.worker.tasks import (
    process_food_image_task,
    process_food_text_task,
    process_food_voice_task,
)


class TaskService:
    """
    Ізольований фасад для роботи з фоновими чергами.
    """

    @staticmethod
    async def submit_image_task(image_bytes: bytes, user_id: int, language: str) -> str:
        task = await process_food_image_task.kiq(image_bytes, user_id, language)
        return task.task_id

    @staticmethod
    async def submit_text_task(text: str, user_id: int, language: str) -> str:
        task = await process_food_text_task.kiq(text, user_id, language)
        return task.task_id

    @staticmethod
    async def submit_voice_task(voice_bytes: bytes, user_id: int, language: str) -> str:
        task = await process_food_voice_task.kiq(voice_bytes, user_id, language)
        return task.task_id

    @staticmethod
    async def get_task_result(task_id: str) -> dict | None:
        result = await broker.result_backend.get_result(task_id)
        if result.is_ready:
            return cast(dict, result.return_value)
        return None
