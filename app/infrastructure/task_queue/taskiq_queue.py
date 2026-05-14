import logging

from app.core.ports.task_queue import ITaskQueue

logger = logging.getLogger(__name__)


class TaskIQAdapter(ITaskQueue):
    """
    TaskIQ adapter for ITaskQueue.

    Task modules are imported lazily to keep api and worker processes isolated.
    All methods accept telegram_id (not internal user id) per the ITaskQueue contract.
    """

    async def submit_text_task(
        self, text: str, telegram_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        from app.worker.tasks import process_food_text_task

        await process_food_text_task.kiq(
            text=text,
            telegram_id=telegram_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    async def submit_image_task(
        self, file_path: str, telegram_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        from app.worker.tasks import process_food_image_task

        await process_food_image_task.kiq(
            file_path=file_path,
            telegram_id=telegram_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    async def submit_voice_task(
        self, file_path: str, telegram_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        from app.worker.tasks import process_food_voice_task

        await process_food_voice_task.kiq(
            file_path=file_path,
            telegram_id=telegram_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    async def submit_replace_item_task(
        self,
        item_id: int,
        new_product_text: str,
        telegram_id: int,
        language: str,
        chat_id: int,
        message_id: int,
    ) -> None:
        from app.worker.tasks import process_replace_item_task

        await process_replace_item_task.kiq(
            item_id=item_id,
            new_product_text=new_product_text,
            telegram_id=telegram_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )
