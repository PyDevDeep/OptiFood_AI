from abc import ABC, abstractmethod
from typing import AsyncGenerator


class ITaskQueue(ABC):
    """
    Абстрактний контракт для роботи з фоновими чергами.
    Ядро не знає, чи це TaskIQ, чи Celery, чи AWS SQS.

    SEMANTIC FIX: параметр перейменовано з user_id на telegram_id.

    Причина: таски є транспортним шаром між api-процесом та worker-процесом.
    Вони не знають про внутрішні PK БД — лише про Telegram-ідентифікатори.
    Worker сам резолвить internal_user_id через uow.users.get_by_telegram_id()
    безпосередньо перед записом у БД.

    Це усуває баг: StorageKey для FSM вимагає telegram_id, але раніше
    отримував internal DB id (наприклад 1 замість 289982178), через що
    натискання кнопки після штрихкоду не оброблялося (Update is not handled).
    """

    @abstractmethod
    async def submit_text_task(
        self, text: str, telegram_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        pass

    @abstractmethod
    async def submit_image_task(
        self,
        file_path: str,
        telegram_id: int,
        language: str,
        chat_id: int,
        message_id: int,
    ) -> None:
        pass

    @abstractmethod
    async def submit_voice_task(
        self,
        file_path: str,
        telegram_id: int,
        language: str,
        chat_id: int,
        message_id: int,
    ) -> None:
        pass

    @abstractmethod
    async def submit_replace_item_task(
        self,
        item_id: int,
        new_product_text: str,
        telegram_id: int,
        language: str,
        chat_id: int,
        message_id: int,
    ) -> None:
        pass


class IPubSubSubscriber(ABC):
    """Абстрактний порт для прослуховування доменних подій від воркера."""

    @abstractmethod
    async def subscribe(self, channel: str) -> AsyncGenerator[dict, None]:
        """Підписується на канал та асинхронно генерує розпарсені payload-словники."""
        yield {}  # КРИТИЧНО: замість pass, щоб Pylance розпізнав це як генератор
