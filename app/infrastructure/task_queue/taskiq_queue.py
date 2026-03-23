import logging

from app.core.ports.task_queue import ITaskQueue

logger = logging.getLogger(__name__)


class TaskIQAdapter(ITaskQueue):
    """
    Інфраструктурний адаптер для TaskIQ.

    FIX: усі імпорти з app.worker.tasks перенесено всередину методів (lazy import).

    Причина: top-level імпорт з worker.tasks змушував api-процес при старті
    завантажувати весь Composition Root воркера — httpx, aiohttp, FoodOrchestrator,
    AIService, Pinecone тощо. Це порушувало ізоляцію між api та worker процесами
    і збільшувало час холодного старту api без жодної функціональної необхідності.

    Lazy import виконується один раз на метод при першому виклику — CPython кешує
    модулі в sys.modules, тому повторних завантажень немає.
    """

    async def submit_text_task(
        self, text: str, user_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        from app.worker.tasks import process_food_text_task

        await process_food_text_task.kiq(
            text=text,
            user_id=user_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    async def submit_image_task(
        self, file_path: str, user_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        from app.worker.tasks import process_food_image_task

        await process_food_image_task.kiq(
            file_path=file_path,
            user_id=user_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    async def submit_voice_task(
        self, file_path: str, user_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        from app.worker.tasks import process_food_voice_task

        await process_food_voice_task.kiq(
            file_path=file_path,
            user_id=user_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )

    async def submit_replace_item_task(
        self,
        item_id: int,
        new_product_text: str,
        user_id: int,
        language: str,
        chat_id: int,
        message_id: int,
    ) -> None:
        from app.worker.tasks import process_replace_item_task

        await process_replace_item_task.kiq(
            item_id=item_id,
            new_product_text=new_product_text,
            user_id=user_id,
            user_language=language,
            chat_id=chat_id,
            message_id=message_id,
        )