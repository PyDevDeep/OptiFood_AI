import json
import logging
from typing import Any

from taskiq import TaskiqEvents

from app.core.exceptions import DomainError
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.cache.redis_client import redis_client
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.worker.broker import broker

logger = logging.getLogger(__name__)


class TaskNotifier:
    """Відповідає виключно за форматування та відправку результатів у Pub/Sub."""

    def __init__(
        self, publisher, chat_id: int, message_id: int, user_id: int, locale: str
    ):
        self.publisher = publisher
        self.base_payload = {
            "chat_id": chat_id,
            "message_id": message_id,
            "user_id": user_id,
            "locale": locale,
        }

    async def emit(self, event_name: str, **kwargs) -> None:
        payload = {**self.base_payload, "event": event_name, **kwargs}
        await self.publisher.publish("task_results", json.dumps(payload))


class FoodTaskCoordinator:
    """Абстрагує спільну логіку збереження та обробки помилок (SRP)."""

    @staticmethod
    async def save_and_notify(
        notifier: TaskNotifier, user_id: int, items: list
    ) -> None:
        # Видалено if not items: return. Делегуємо валідацію сервісу, який кине DomainError
        async with UnitOfWork(AsyncSessionLocal) as uow:
            result = await NutritionService.process_and_save_meal(user_id, items, uow)

        await notifier.emit("meal_saved", result=result)

    @staticmethod
    def cleanup(file_path: str | None) -> None:
        if file_path:
            try:
                MediaService.delete_file(file_path)
            except Exception as e:
                logger.error(f"Cleanup failed for {file_path}: {e}")


# ==========================================
# ТАСКИ (ENTRY POINTS)
# ==========================================
@broker.on_event(
    TaskiqEvents.WORKER_STARTUP
)  # Тригериться для кожного воркер-процесу окремо
async def worker_startup_event(state) -> None:
    import logging

    logging.info("Warming up NLP models...")
    from app.core.skills.text_normalizer import normalizer

    normalizer.normalize("тест", "uk")
    logging.info("NLP models are ready.")


@broker.task(task_name="process_food_text_task")
async def process_food_text_task(
    text: str, user_telegram_id: int, user_language: str, chat_id: int, message_id: int
) -> None:
    # --- ШТУЧНА ПОМИЛКА ДЛЯ ТЕСТУ SENTRY ---
    # raise RuntimeError("SENTRY WORKER TEST CRASH: TaskIQ Integration")
    notifier = TaskNotifier(
        redis_client, chat_id, message_id, user_telegram_id, user_language
    )
    try:
        res = await FoodOrchestrator.process_text_log(text, user_language)
        await FoodTaskCoordinator.save_and_notify(
            notifier, user_telegram_id, res.get("items", [])
        )
    except DomainError as e:
        await notifier.emit("error", error_code=str(e))


@broker.task(task_name="process_food_voice_task")
async def process_food_voice_task(
    file_path: str,
    user_telegram_id: int,
    user_language: str,
    chat_id: int,
    message_id: int,
) -> None:
    notifier = TaskNotifier(
        redis_client, chat_id, message_id, user_telegram_id, user_language
    )
    try:
        voice_bytes = await MediaService.get_file_bytes(file_path)
        res = await FoodOrchestrator.process_voice_log(voice_bytes, user_language)

        if text := res.get("transcribed_text"):
            await notifier.emit("voice_transcribed", text=text)

        await FoodTaskCoordinator.save_and_notify(
            notifier, user_telegram_id, res.get("items", [])
        )
    except DomainError as e:
        await notifier.emit("error", error_code=str(e))
    finally:
        FoodTaskCoordinator.cleanup(file_path)


@broker.task(task_name="process_food_image_task")
async def process_food_image_task(
    file_path: str,
    user_telegram_id: int,
    user_language: str,
    chat_id: int,
    message_id: int,
) -> None:
    notifier = TaskNotifier(
        redis_client, chat_id, message_id, user_telegram_id, user_language
    )
    try:
        img_bytes = await MediaService.get_file_bytes(file_path)
        res = await FoodOrchestrator.process_image_log(img_bytes, user_language)

        if res.get("barcode_found"):
            await notifier.emit("barcode_found", product=res.get("product"))
            return

        await FoodTaskCoordinator.save_and_notify(
            notifier, user_telegram_id, res.get("items", [])
        )
    except DomainError as e:
        await notifier.emit("error", error_code=str(e))
    finally:
        FoodTaskCoordinator.cleanup(file_path)
