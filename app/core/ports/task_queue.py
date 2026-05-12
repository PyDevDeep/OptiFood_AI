from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from typing import Any


class ITaskQueue(ABC):
    """
    Abstract contract for background task queues (TaskIQ, Celery, SQS, etc.).

    All methods accept telegram_id rather than an internal DB PK:
    tasks are a transport layer between the API and worker processes and carry
    only Telegram identifiers. The worker resolves the internal user ID itself
    via uow.users.get_by_telegram_id() before writing to the DB.

    This fixes the FSM StorageKey bug where passing internal_id (e.g. 1) instead
    of telegram_id (e.g. 289982178) caused barcode callbacks to go unhandled.
    """

    @abstractmethod
    async def submit_text_task(
        self, text: str, telegram_id: int, language: str, chat_id: int, message_id: int
    ) -> None:
        """Enqueue a text-based food recognition task."""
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
        """Enqueue an image-based food recognition task."""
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
        """Enqueue a voice transcription + food recognition task."""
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
        """Enqueue a task to replace a meal item with re-recognized product data."""
        pass


class IPubSubSubscriber(ABC):
    """Abstract port for listening to domain events published by the worker."""

    @abstractmethod
    async def subscribe(self, channel: str) -> AsyncGenerator[dict[str, Any]]:
        """Subscribe to a channel and yield parsed payload dicts asynchronously."""
        yield {}  # yield instead of pass so Pylance recognises this as a generator
