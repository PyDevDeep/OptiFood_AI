import json
import logging
import traceback
from typing import Any

import aiohttp
import httpx
from taskiq import TaskiqEvents

from app.config import settings
from app.core.exceptions import DomainError
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.ai_service import AIService
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import MealService
from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    TextRecognitionPipeline,
)
from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex
from app.infrastructure.cache.redis_client import (
    FoodCache,
    RedisEmbeddingCache,
    redis_client,
)
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.infrastructure.database.vector_store import PineconeVectorStore
from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient
from app.infrastructure.parsing.file_provider import FileParsingRuleProvider
from app.schemas.food import FoodItemDTO
from app.worker.broker import broker

logger = logging.getLogger(__name__)

# --- GLOBAL WORKER STATE ---
_http_client: httpx.AsyncClient | None = None
_aiohttp_session: aiohttp.ClientSession | None = None
_orchestrator: FoodOrchestrator | None = None


@broker.on_event(TaskiqEvents.WORKER_SHUTDOWN)
async def worker_shutdown_event(state) -> None:
    """Гарантоване закриття сокетів при зупинці воркера."""
    logger.info("Closing HTTP connection pools...")
    if _http_client:
        await _http_client.aclose()
    if _aiohttp_session:
        await _aiohttp_session.close()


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
        payload = {
            "event": event,
            "user_id": self.user_id,
            "chat_id": self.chat_id,
            "message_id": self.message_id,
            "user_language": self.user_language,
            **kwargs,
        }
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
            raise DomainError("recognition-failed")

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
# STARTUP EVENT
# ==========================================
@broker.on_event(TaskiqEvents.WORKER_STARTUP)
async def worker_startup_event(state) -> None:
    global _http_client, _aiohttp_session, _orchestrator

    logger.info("Initializing HTTP connection pools...")
    _http_client = httpx.AsyncClient(timeout=10.0)
    _aiohttp_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=11))

    if _http_client is None or _aiohttp_session is None:
        raise RuntimeError("Failed to initialize HTTP connection pools.")

    logger.info("Instantiating Infrastructure Adapters...")
    food_cache = FoodCache(redis_client=redis_client)

    # НОВЕ: Створюємо адаптер кешу та передаємо його в AIService
    embedding_cache = RedisEmbeddingCache(redis_client=redis_client)
    AIService.initialize_cache(embedding_cache)

    vector_store = PineconeVectorStore(
        http_client=_http_client,
        api_key=settings.PINECONE_API_KEY.get_secret_value(),
        index_host=settings.PINECONE_INDEX_HOST,
    )
    external_client = OpenFoodFactsClient(session=_aiohttp_session)
    fuzzy_index = FuzzyProductIndex(threshold=settings.FUZZY_SEARCH_THRESHOLD)
    rule_provider = FileParsingRuleProvider()

    logger.info("Warming up FuzzyProductIndex (Rapidfuzz) from DB...")
    async with UnitOfWork(AsyncSessionLocal) as uow:
        await fuzzy_index.load_from_db(uow)

    logger.info("Assembling Domain Pipelines and Orchestrator...")
    text_pipeline = TextRecognitionPipeline(
        cache=food_cache,
        fuzzy_index=fuzzy_index,
        vector_store=vector_store,
        rule_provider=rule_provider,
    )
    image_pipeline = ImageRecognitionPipeline(external_client=external_client)

    _orchestrator = FoodOrchestrator(
        text_pipeline=text_pipeline, image_pipeline=image_pipeline
    )

    logger.info("Warming up NLP models (pymorphy3)...")
    from app.core.skills.text_normalizer import normalizer

    normalizer.normalize("тест", "uk")

    logger.info("Worker is fully warmed up and Composition Root is ready.")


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
            if not _orchestrator:
                raise RuntimeError("Orchestrator was not initialized in WORKER_STARTUP")
            res = await _orchestrator.process_text_log(uow, text, user_language)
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

        from app.core.skills.voice import transcribe_voice

        transcribed_text = await transcribe_voice(voice_bytes, user_language)

        if not transcribed_text:
            raise DomainError("recognition-failed")

        await notifier.emit("voice_transcribed", text=transcribed_text)

        async with UnitOfWork(AsyncSessionLocal) as uow:
            if not _orchestrator:
                raise RuntimeError("Orchestrator was not initialized in WORKER_STARTUP")
            res = await _orchestrator.process_text_log(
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
            if not _orchestrator:
                raise RuntimeError("Orchestrator was not initialized in WORKER_STARTUP")
            res = await _orchestrator.process_image_log(uow, img_bytes, user_language)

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


@broker.task(task_name="process_replace_item_task")
async def process_replace_item_task(
    item_id: int,
    new_product_text: str,
    user_id: int,
    user_language: str,
    chat_id: int,
    message_id: int,
) -> None:
    """
    Замінює продукт у існуючому MealItem.

    Маршрут успіху:
      1. _orchestrator.process_text_log — повний pipeline (Cache→Fuzzy→Pinecone→LLM).
      2. MealService.replace_item_product — зберігає стару вагу, замінює продукт.
      3. Pub/Sub: 'item_replaced' з оновленим MealResponseDTO.

    Маршрут помилки:
      - Перед будь-якими змінами дістаємо оригінальний стан прийому.
      - При помилці надсилаємо 'item_replace_failed' — pubsub відновить картку in-place.
    """
    notifier = TaskNotifier(redis_client, user_id, chat_id, message_id, user_language)

    # Дістаємо оригінальний стан ДО будь-яких змін для відновлення при помилці
    original_meal_dto = None
    try:
        async with UnitOfWork(AsyncSessionLocal) as uow:
            item_ctx = await uow.meals.get_item_and_product_data(item_id)
            if item_ctx:
                # item_ctx — NamedTuple, доступ через атрибути
                meal_orm = await uow.meals.get_full_meal(item_ctx.meal_id)
                meal_service = MealService(uow)
                original_meal_dto = meal_service._map_meal_to_dto(meal_orm)
    except Exception as e:
        logger.warning(f"Could not prefetch original meal for item {item_id}: {e}")

    # Основна логіка заміни
    try:
        async with UnitOfWork(AsyncSessionLocal) as uow:
            if not _orchestrator:
                raise RuntimeError("Orchestrator was not initialized in WORKER_STARTUP")

            # Використовуємо instance _orchestrator, а не classmethod FoodOrchestrator
            res = await _orchestrator.process_text_log(
                uow, new_product_text, user_language
            )
            if not res.items:
                raise DomainError("recognition-failed")

            new_product_dto = res.items[0]

            meal_service = MealService(uow)
            result = await meal_service.replace_item_product(
                user_id=user_id,
                item_id=item_id,
                new_product_dto=new_product_dto,
            )

        await notifier.emit("item_replaced", result=result)

    except DomainError as e:
        await notifier.emit(
            "item_replace_failed",
            error_code=str(e),
            original_meal=original_meal_dto,
        )
    except Exception as e:
        logger.exception(f"Unhandled error in replace_item task: {e}")
        await notifier.emit(
            "item_replace_failed",
            error_code="internal_error",
            original_meal=original_meal_dto,
        )
