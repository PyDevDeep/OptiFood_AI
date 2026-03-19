import json
import logging
import traceback
from typing import Any

from taskiq import TaskiqEvents

from app.core.exceptions import DomainError
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import MealService
from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex
from app.infrastructure.cache.redis_client import redis_client
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.schemas.food import FoodItemDTO
from app.worker.broker import broker

logger = logging.getLogger(__name__)


def pydantic_encoder(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")


class TaskNotifier:
    """Відповідає виключно за форматування та відправку результатів у Pub/Sub."""

    def __init__(
        self, publisher, user_id: int, chat_id: int, message_id: int, user_language: str
    ):
        self.publisher = publisher
        self.user_id = user_id
        self.chat_id = chat_id
        self.message_id = message_id
        self.user_language = user_language

    async def emit(self, event: str, **kwargs) -> None:
        # Відновлюємо жорсткий контракт: метадані роутингу + бізнес-дані
        payload = {
            "event": event,
            "user_id": self.user_id,  # ДОДАНО (відновлено повний контракт)
            "chat_id": self.chat_id,
            "message_id": self.message_id,
            "user_language": self.user_language,
            **kwargs,
        }

        # Логуємо вихідну подію для відлагодження Pub/Sub
        logger.debug(f"Emitting event '{event}' to Pub/Sub for user {self.user_id}")
        await self.publisher.publish(
            "task_results", json.dumps(payload, default=pydantic_encoder)
        )


class FoodTaskCoordinator:
    """Абстрагує спільну логіку збереження та обробки помилок (SRP)."""

    @staticmethod
    async def save_and_notify(
        uow, notifier: TaskNotifier, user_id: int, items: list[FoodItemDTO]
    ) -> None:
        if not items:
            logger.warning(f"No items to save for user {user_id}")
            raise DomainError("recognition_failed")

        meal_service = MealService(uow)
        result = await meal_service.process_and_save_meal(user_id, items)
        await notifier.emit("meal_saved", result=result)

    @staticmethod
    def cleanup(file_path: str | None) -> None:
        if file_path:
            try:
                MediaService.delete_file(file_path)
            except Exception as e:
                logger.error(f"Cleanup failed for {file_path}: {e}")


# ==========================================
# STARTUP EVENT (ВОРКАП МОДЕЛЕЙ)
# ==========================================
@broker.on_event(TaskiqEvents.WORKER_STARTUP)
async def worker_startup_event(state) -> None:
    """Ініціалізація важких ресурсів при старті кожного воркера."""
    logger.info("Warming up NLP models (pymorphy3)...")
    from app.core.skills.text_normalizer import normalizer

    normalizer.normalize("тест", "uk")

    logger.info("Warming up FuzzyProductIndex (Rapidfuzz)...")
    await FuzzyProductIndex.initialize()
    logger.info("Worker is fully warmed up and ready.")


# ==========================================
# ТАСКИ (ENTRY POINTS)
# ==========================================


@broker.task(task_name="process_food_text_task")
async def process_food_text_task(
    text: str, user_id: int, user_language: str, chat_id: int, message_id: int
) -> None:
    notifier = TaskNotifier(redis_client, user_id, chat_id, message_id, user_language)
    try:
        async with UnitOfWork(AsyncSessionLocal) as uow:
            res = await FoodOrchestrator.process_text_log(uow, text, user_language)
            await FoodTaskCoordinator.save_and_notify(uow, notifier, user_id, res.items)
    except DomainError as e:
        await notifier.emit("error", error_code=str(e))
    except Exception as e:
        logger.exception(f"Unhandled error in text task: {e}")
        await notifier.emit("error", error_code="internal_error")


@broker.task(task_name="process_food_voice_task")
async def process_food_voice_task(
    file_path: str, user_id: int, user_language: str, chat_id: int, message_id: int
) -> None:
    notifier = TaskNotifier(redis_client, user_id, chat_id, message_id, user_language)
    try:
        voice_bytes = await MediaService.get_file_bytes(file_path)

        # 1. ТРАНСКРИБОВУЄМО ОДРАЗУ
        from app.core.skills.voice import transcribe_voice

        transcribed_text = await transcribe_voice(voice_bytes, user_language)

        if not transcribed_text:
            raise DomainError("recognition_failed")

        # 2. МИТТЄВО ВІДПРАВЛЯЄМО РЕЗУЛЬТАТ В TELEGRAM
        await notifier.emit("voice_transcribed", text=transcribed_text)

        # 3. ТІЛЬКИ ТЕПЕР ПЕРЕДАЄМО ТЕКСТ В ОРКЕСТРАТОР
        async with UnitOfWork(AsyncSessionLocal) as uow:
            # Використовуємо існуючий метод process_text_log замість process_voice_log
            res = await FoodOrchestrator.process_text_log(
                uow, transcribed_text, user_language
            )

            await FoodTaskCoordinator.save_and_notify(uow, notifier, user_id, res.items)

    except DomainError as e:
        await notifier.emit("error", error_code=str(e))
    except Exception as e:
        logger.exception(f"Unhandled error in voice task: {e}")
        await notifier.emit("error", error_code="internal_error")
    finally:
        FoodTaskCoordinator.cleanup(file_path)


@broker.task(task_name="process_food_image_task")
async def process_food_image_task(
    file_path: str, user_id: int, user_language: str, chat_id: int, message_id: int
) -> None:
    notifier = TaskNotifier(redis_client, user_id, chat_id, message_id, user_language)
    try:
        img_bytes = await MediaService.get_file_bytes(file_path)
        async with UnitOfWork(AsyncSessionLocal) as uow:
            res = await FoodOrchestrator.process_image_log(
                uow, img_bytes, user_language
            )

            if res.barcode_found:
                logger.info(
                    f"Barcode processing success for user {user_id}, "
                    f"barcode={res.barcode}"
                )
                await notifier.emit("barcode_found", product=res.product)
                return

            await FoodTaskCoordinator.save_and_notify(uow, notifier, user_id, res.items)
    except DomainError as e:
        await notifier.emit("error", error_code=str(e))
    except Exception as e:
        logger.exception(f"Unhandled error in image task: {e}")
        await notifier.emit("error", error_code="internal_error")
    finally:
        FoodTaskCoordinator.cleanup(file_path)
