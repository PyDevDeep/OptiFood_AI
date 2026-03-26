import json
import logging
import traceback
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
    TextRecognitionPipeline,
)

# CONSISTENCY FIX: transcribe_voice перенесено з lazy import всередині
# process_food_voice_task на рівень модуля — уніфікація з усіма іншими
# залежностями воркера. Lazy import не мав архітектурного обґрунтування:
# voice.py є частиною core/skills і завантажується при WORKER_STARTUP
# разом з іншими пайплайнами. CPython кешує модуль в sys.modules — повторних
# завантажень при кожному виклику таски не відбувається в обох варіантах.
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
# Singleton усунено з MediaService. Worker зберігає екземпляр у модульній
# змінній — аналогічно _orchestrator. Ізоляція між тасками зберігається:
# LocalMediaStorage є stateless, тому один екземпляр безпечний для будь-якого
# рівня concurrency.
_http_client: httpx.AsyncClient | None = None
_aiohttp_session: aiohttp.ClientSession | None = None
_orchestrator: FoodOrchestrator | None = None
_media_service: MediaService | None = None
_uow_factory: Callable[[], IUnitOfWork] | None = None
_redis: Redis | None = None


# ==========================================
# GUARD GETTERS — типобезпечний доступ до глобального стану
# ==========================================
# Геттери гарантують: (a) Mypy/Pylance не бачить None у місцях виклику,
# (b) RuntimeError при зверненні до неініціалізованого ресурсу
# замість AttributeError з незрозумілим stacktrace.
# Паттерн узгоджений з існуючим guard clause для _orchestrator.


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
        self,
        publisher,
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

    async def emit(self, event: str, **kwargs) -> None:
        payload = {
            "event": event,
            "user_id": self.telegram_id,  # payload key залишається user_id для pubsub.py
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
    """Абстрагує спільну логіку збереження та обробки помилок (SRP)."""

    @staticmethod
    async def save_and_notify(
        uow, notifier: TaskNotifier, telegram_id: int, items: list[FoodItemDTO]
    ) -> None:
        if not items:
            logger.warning(f"No items to save for user {telegram_id}")
            raise DomainError("recognition-failed")

        # Резолвимо internal DB id безпосередньо перед записом.
        # Таски оперують telegram_id — лише БД потребує internal PK.
        db_user = await uow.users.get_by_telegram_id(telegram_id)
        if not db_user:
            raise DomainError("recognition-failed")
        internal_user_id = db_user.id

        meal_service = MealService(uow)
        result = await meal_service.process_and_save_meal(internal_user_id, items)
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

    # 1. Ініціалізація мережевих клієнтів
    _http_client = httpx.AsyncClient(timeout=30.0)
    _aiohttp_session = aiohttp.ClientSession()

    # Singleton усунено: створюємо інстанс MediaService з LocalMediaStorage.
    # Зберігаємо в модульній змінній — аналогічно _orchestrator.
    from app.infrastructure.storage.local_media import LocalMediaStorage

    _media_service = MediaService(LocalMediaStorage())

    # DIP FIX: UoW-фабрика зберігається в модульній змінній — аналогічно
    # _orchestrator та _media_service. Таски використовують _uow_factory()
    # замість інлайн UnitOfWork(AsyncSessionLocal), що дозволяє підмінити
    # реалізацію в тестах без зміни коду тасок.
    from functools import partial

    _uow_factory = partial(UnitOfWork, AsyncSessionLocal)

    # Redis клієнт: конструюється тут, а не при імпорті модуля.
    # decode_responses=True — воркер читає/пише рядки (FoodCache, Pub/Sub).
    _redis = Redis(
        host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0, decode_responses=True
    )

    # 2. Ініціалізація інфраструктурних адаптерів
    cache = FoodCache(_get_redis())

    vector_store = PineconeVectorStore(
        http_client=_http_client,
        api_key=settings.PINECONE_API_KEY.get_secret_value(),
        index_host=settings.PINECONE_INDEX_HOST,
    )

    external_client = OpenFoodFactsClient(_aiohttp_session)
    rule_provider = FileParsingRuleProvider()

    product_provider = AsyncProductProvider(AsyncSessionLocal)

    # 3. Ініціалізація Fuzzy Index
    fuzzy_index = FuzzyProductIndex(threshold=settings.FUZZY_SEARCH_THRESHOLD)

    logger.info("Warming up FuzzyProductIndex (Rapidfuzz) from DB...")
    async with _get_uow_factory()() as uow:
        raw_products = await uow.products.get_top_products_for_cache(
            limit=settings.FUZZY_CACHE_LIMIT
        )
    fuzzy_index.load(raw_products)

    # 4. Збірка доменних пайплайнів (DI)
    text_pipeline = TextRecognitionPipeline(
        cache=cache,
        fuzzy_index=fuzzy_index,
        vector_store=vector_store,
        rule_provider=rule_provider,
        product_provider=product_provider,
    )

    image_pipeline = ImageRecognitionPipeline(
        external_client=external_client,
        product_provider=product_provider,
        rule_provider=rule_provider,
    )

    # Ін'єкція кеш-адаптера для ембедингів у AIService
    AIService.initialize_cache(RedisEmbeddingCache(_get_redis()))

    # 5. Ініціалізація єдиного фасаду
    _orchestrator = FoodOrchestrator(
        text_pipeline=text_pipeline,
        image_pipeline=image_pipeline,
    )

    logger.info("Worker resources initialized successfully.")


# ==========================================
# ТАСКИ (ENTRY POINTS)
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

        # ФАЗА 1: мережеві та важкі обчислення БЕЗ транзакції БД
        res = await _orchestrator.process_image_log(img_bytes, user_language)

        if res.barcode_found:
            logger.info(
                f"Barcode processing success for user {telegram_id}, barcode={res.barcode}"
            )
            await notifier.emit("barcode_found", product=res.product)
            return

        # ФАЗА 2: запис результату з короткою write транзакцією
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
    Замінює продукт у існуючому MealItem.

    Три фази — DB-транзакція ніколи не тримається відкритою під час мережевих запитів:
      Фаза 1 [UoW: read-only]  — prefetch оригінального стану.
      Фаза 2 [No UoW]          — мережеві запити через orchestrator.
      Фаза 3 [UoW: write]      — короткий запис результату.
    """
    notifier = TaskNotifier(
        _get_redis(), telegram_id, chat_id, message_id, user_language
    )

    # ФАЗА 1: prefetch оригінального стану (коротка read-only транзакція)
    original_meal_dto = None
    try:
        async with _get_uow_factory()() as uow:
            item_ctx = await uow.meals.get_item_and_product_data(item_id)
            if item_ctx:
                meal_service = MealService(uow)
                # ВИПРАВЛЕНО: Додано telegram_id відповідно до нового контракту
                original_meal_dto = await meal_service.get_meal(
                    telegram_id, item_ctx.meal_id
                )
    except Exception as e:
        logger.warning(f"Could not prefetch original meal for item {item_id}: {e}")

    # ФАЗА 2: мережеві запити — БЕЗ відкритої DB-транзакції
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

    # ФАЗА 3: запис у БД — коротка write транзакція після завершення мережі
    try:
        async with _get_uow_factory()() as uow:
            # ЗНИЩЕНО: Ручний резолвинг db_user. Сервіс тепер робить це сам.
            result = await MealService(uow).replace_item_product(
                telegram_id=telegram_id,  # ВИПРАВЛЕНО: передаємо правильний параметр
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
