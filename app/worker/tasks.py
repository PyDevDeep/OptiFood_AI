import json
import logging
from typing import Any, Callable

import aiohttp
import httpx
from redis.asyncio import Redis
from taskiq import TaskiqEvents

from app.config import settings
from app.core.exceptions import DomainError
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.ports.uow import IUnitOfWork
from app.core.services.ai_service import AIService
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import MealService
from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    ProductIndexer,
    TextRecognitionPipeline,
)
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex
from app.infrastructure.cache.redis_client import FoodCache, RedisEmbeddingCache
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.infrastructure.database.vector_store import PineconeVectorStore
from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient
from app.infrastructure.parsing.file_provider import FileParsingRuleProvider
from app.infrastructure.product_provider import AsyncProductProvider
from app.schemas.food import FoodItemDTO
from app.worker.broker import broker

logger = logging.getLogger(__name__)

# --- GLOBAL WORKER STATE ---
# Module-level singletons initialized in WORKER_STARTUP.
# LocalMediaStorage is stateless so a single instance is safe at any concurrency level.
_http_client: httpx.AsyncClient | None = None
_aiohttp_session: aiohttp.ClientSession | None = None
_orchestrator: FoodOrchestrator | None = None
_media_service: MediaService | None = None
_uow_factory: Callable[[], IUnitOfWork] | None = None
_redis: Redis | None = None

# ==========================================
# GUARD GETTERS — type-safe access to global state
# ==========================================
# Getters ensure (a) Pylance sees non-None types at call sites, and
# (b) a RuntimeError with a clear message is raised if a resource was not initialized.


def _get_orchestrator() -> FoodOrchestrator:
    if not _orchestrator:
        raise RuntimeError("Orchestrator was not initialized in WORKER_STARTUP")
    return _orchestrator


def _get_uow_factory() -> Callable[[], IUnitOfWork]:
    if not _uow_factory:
        raise RuntimeError("UoW factory was not initialized in WORKER_STARTUP")
    return _uow_factory


def _get_media_service() -> MediaService:
    if not _media_service:
        raise RuntimeError("MediaService was not initialized in WORKER_STARTUP")
    return _media_service


def _get_redis() -> Redis:
    if not _redis:
        raise RuntimeError("Redis was not initialized in WORKER_STARTUP")
    return _redis


@broker.on_event(TaskiqEvents.WORKER_SHUTDOWN)
async def worker_shutdown_event(state: Any) -> None:
    """Close all HTTP connection pools on worker shutdown."""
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
    """Formats task results and publishes them to a Redis Pub/Sub channel."""

    def __init__(
        self,
        publisher: Any,
        telegram_id: int,
        chat_id: int,
        message_id: int,
        user_language: str,
    ):
        self.publisher = publisher
        self.telegram_id = telegram_id
        self.chat_id = chat_id
        self.message_id = message_id
        self.user_language = user_language

    async def emit(self, event: str, **kwargs: Any) -> None:
        payload: dict[str, Any] = {
            "event": event,
            "user_id": self.telegram_id,  # pubsub.py expects the key "user_id"
            "chat_id": self.chat_id,
            "message_id": self.message_id,
            "user_language": self.user_language,
            **kwargs,
        }
        logger.debug(f"Emitting event '{event}' to Pub/Sub for user {self.telegram_id}")
        await self.publisher.publish(
            "task_results", json.dumps(payload, default=pydantic_encoder)
        )


class FoodTaskCoordinator:
    """Shared save-and-notify logic for all food recognition tasks."""

    @staticmethod
    async def save_and_notify(
        uow: IUnitOfWork, notifier: TaskNotifier, telegram_id: int, items: list[FoodItemDTO]
    ) -> None:
        if not items:
            logger.warning(f"No items to save for user {telegram_id}")
            raise DomainError("recognition-failed")

        meal_service = MealService(uow)

        result = await meal_service.process_and_save_meal(
            telegram_id=telegram_id, raw_items=items
        )

        await notifier.emit("meal_saved", result=result)

    @staticmethod
    def cleanup(file_path: str | None) -> None:
        if file_path:
            try:
                _get_media_service().delete_file(file_path)
            except Exception as e:
                logger.error(f"Cleanup failed for {file_path}: {e}")


# ==========================================
# STARTUP EVENT — Composition Root
# ==========================================
@broker.on_event(TaskiqEvents.WORKER_STARTUP)
async def worker_startup_event(state: Any) -> None:
    global \
        _http_client, \
        _aiohttp_session, \
        _orchestrator, \
        _media_service, \
        _uow_factory, \
        _redis

    logger.info("Initializing worker resources (Composition Root)...")

    # 1. Network clients
    _http_client = httpx.AsyncClient(timeout=30.0)
    _aiohttp_session = aiohttp.ClientSession()

    from app.infrastructure.storage.local_media import LocalMediaStorage

    _media_service = MediaService(LocalMediaStorage())

    # UoW factory stored as a module variable so tasks can swap the implementation in tests.
    from functools import partial

    _uow_factory = partial(UnitOfWork, AsyncSessionLocal)

    # Redis client constructed at startup, not at import time.
    # decode_responses=True: worker reads/writes strings (FoodCache, Pub/Sub).
    _redis = Redis(
        host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0, decode_responses=True
    )

    # 2. Infrastructure adapters
    cache = FoodCache(_get_redis())

    vector_store = PineconeVectorStore(
        http_client=_http_client,
        api_key=settings.PINECONE_API_KEY.get_secret_value(),
        index_host=settings.PINECONE_INDEX_HOST,
    )

    external_client = OpenFoodFactsClient(_aiohttp_session)
    rule_provider = FileParsingRuleProvider()

    product_provider = AsyncProductProvider(AsyncSessionLocal)

    # 3. Fuzzy index warm-up
    fuzzy_index = FuzzyProductIndex(threshold=settings.FUZZY_SEARCH_THRESHOLD)

    logger.info("Warming up FuzzyProductIndex (Rapidfuzz) from DB...")
    async with _get_uow_factory()() as uow:
        raw_products = await uow.products.get_top_products_for_cache(
            limit=settings.FUZZY_CACHE_LIMIT
        )
    fuzzy_index.load(raw_products)

    indexer = ProductIndexer(cache=cache, vector_store=vector_store)

    # 4. Domain pipelines (DI)
    text_pipeline = TextRecognitionPipeline(
        cache=cache,
        fuzzy_index=fuzzy_index,
        vector_store=vector_store,
        rule_provider=rule_provider,
        product_provider=product_provider,
        indexer=indexer,
    )

    image_pipeline = ImageRecognitionPipeline(
        external_client=external_client,
        product_provider=product_provider,
        rule_provider=rule_provider,
        indexer=indexer,
    )

    AIService.initialize_cache(RedisEmbeddingCache(_get_redis()))

    # 5. Orchestrator facade
    _orchestrator = FoodOrchestrator(
        text_pipeline=text_pipeline,
        image_pipeline=image_pipeline,
    )

    logger.info("Worker resources initialized successfully.")


# ==========================================
# TASKS (ENTRY POINTS)
# ==========================================


@broker.task(task_name="process_food_text_task")
async def process_food_text_task(
    text: str, telegram_id: int, user_language: str, chat_id: int, message_id: int
) -> None:
    notifier = TaskNotifier(
        _get_redis(), telegram_id, chat_id, message_id, user_language
    )

    try:
        res = await _get_orchestrator().process_text_log(text, user_language)

        async with _get_uow_factory()() as uow:
            await FoodTaskCoordinator.save_and_notify(
                uow, notifier, telegram_id, res.items
            )
    except DomainError as e:
        await notifier.emit("error", error_code=str(e))
    except Exception as e:
        logger.exception(f"Unhandled error in text task: {e}")
        await notifier.emit("error", error_code="internal_error")


@broker.task(task_name="process_food_voice_task")
async def process_food_voice_task(
    file_path: str, telegram_id: int, user_language: str, chat_id: int, message_id: int
) -> None:
    notifier = TaskNotifier(
        _get_redis(), telegram_id, chat_id, message_id, user_language
    )
    try:
        voice_bytes = await _get_media_service().get_file_bytes(file_path)

        transcribed_text = await transcribe_voice(voice_bytes, user_language)

        if not transcribed_text:
            raise DomainError("recognition-failed")

        await notifier.emit("voice_transcribed", text=transcribed_text)

        res = await _get_orchestrator().process_text_log(
            transcribed_text, user_language
        )

        async with _get_uow_factory()() as uow:
            await FoodTaskCoordinator.save_and_notify(
                uow, notifier, telegram_id, res.items
            )

    except DomainError as e:
        await notifier.emit("error", error_code=str(e))
    except Exception as e:
        logger.exception(f"Unhandled error in voice task: {e}")
        await notifier.emit("error", error_code="internal_error")
    finally:
        FoodTaskCoordinator.cleanup(file_path)


@broker.task(task_name="process_food_image_task")
async def process_food_image_task(
    file_path: str, telegram_id: int, user_language: str, chat_id: int, message_id: int
) -> None:
    notifier = TaskNotifier(
        _get_redis(), telegram_id, chat_id, message_id, user_language
    )
    try:
        img_bytes = await _get_media_service().get_file_bytes(file_path)

        if not _orchestrator:
            raise RuntimeError("Orchestrator was not initialized in WORKER_STARTUP")

        # Phase 1: network calls outside a DB transaction
        res = await _orchestrator.process_image_log(img_bytes, user_language)

        if res.barcode_found:
            logger.info(
                f"Barcode processing success for user {telegram_id}, barcode={res.barcode}"
            )
            await notifier.emit("barcode_found", product=res.product)
            return

        # Phase 2: short write transaction
        async with _get_uow_factory()() as uow:
            await FoodTaskCoordinator.save_and_notify(
                uow, notifier, telegram_id, res.items
            )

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
    telegram_id: int,
    user_language: str,
    chat_id: int,
    message_id: int,
) -> None:
    """
    Replace the product in an existing MealItem.

    Three phases so the DB transaction is never held open during network calls:
      Phase 1 [UoW: read-only] — prefetch the original item state.
      Phase 2 [No UoW]         — network calls via the orchestrator.
      Phase 3 [UoW: write]     — short write transaction.
    """
    notifier = TaskNotifier(
        _get_redis(), telegram_id, chat_id, message_id, user_language
    )

    # Phase 1: prefetch original state (short read-only transaction)
    original_meal_dto = None
    try:
        async with _get_uow_factory()() as uow:
            item_ctx = await uow.meals.get_item_and_product_data(item_id)
            if item_ctx:
                meal_service = MealService(uow)
                original_meal_dto = await meal_service.get_meal(
                    telegram_id, item_ctx.meal_id
                )
    except Exception as e:
        logger.warning(f"Could not prefetch original meal for item {item_id}: {e}")

    # Phase 2: network calls — no open DB transaction
    try:
        res = await _get_orchestrator().process_text_log(
            new_product_text, user_language
        )

        if not res.items:
            raise DomainError("recognition-failed")

        new_product_dto = res.items[0]

    except DomainError as e:
        await notifier.emit(
            "item_replace_failed",
            error_code=str(e),
            original_meal=original_meal_dto,
        )
        return
    except Exception as e:
        logger.exception(f"Unhandled error in replace_item orchestrator phase: {e}")
        await notifier.emit(
            "item_replace_failed",
            error_code="internal_error",
            original_meal=original_meal_dto,
        )
        return

    # Phase 3: short write transaction after network calls complete
    try:
        async with _get_uow_factory()() as uow:
            result = await MealService(uow).replace_item_product(
                telegram_id=telegram_id,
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
        logger.exception(f"Unhandled error in replace_item write phase: {e}")
        await notifier.emit(
            "item_replace_failed",
            error_code="internal_error",
            original_meal=original_meal_dto,
        )
