from abc import ABC, abstractmethod


class ITaskQueue(ABC):
    """
    Абстрактний контракт для роботи з фоновими чергами.
    Ядро не знає, чи це TaskIQ, чи Celery, чи AWS SQS.
    """

    @abstractmethod
    async def submit_text_task(
        self, text: str, user_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        pass

    @abstractmethod
    async def submit_image_task(
        self, file_path: str, user_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        pass

    @abstractmethod
    async def submit_voice_task(
        self, file_path: str, user_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        pass

    @abstractmethod
    async def submit_replace_item_task(
        self,
        item_id: int,
        new_product_text: str,
        user_id: int,
        language: str,
        chat_id: int,
        message_id: int,
    ) -> None:
        """
        Запускає фонову таску для заміни продукту в існуючому MealItem.
        new_product_text пройде повний pipeline: Cache → Fuzzy → Pinecone → LLM.
        """
        pass
