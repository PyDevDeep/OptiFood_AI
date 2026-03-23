import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import partial
from logging.handlers import RotatingFileHandler

import sentry_sdk
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import Update
from aiogram_i18n import I18nMiddleware
from fastapi import FastAPI, HTTPException, Request
from redis.asyncio import Redis

from app.bot.handlers.admin import admin_router
from app.bot.handlers.common import router as common_router
from app.bot.handlers.errors import router as errors_router
from app.bot.handlers.food import router as food_router
from app.bot.middlewares.state_clear import command_state_clear_middleware
from app.bot.middlewares.throttling import AntiSpamMiddleware, QuotaMiddleware
from app.bot.middlewares.user_context import UserContextMiddleware
from app.bot.pubsub import listen_task_results
from app.config import settings
from app.core.services.analytics_service import AnalyticsService
from app.core.services.nutrition_service import MealService
from app.core.services.user_service import UserService
from app.infrastructure.cache.redis_client import FoodCache, RedisEmbeddingCache
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.worker.broker import broker

# Створюємо папку логів програмно (захист від помилок монтування)
log_dir = "/app/logs"
if not os.path.exists(log_dir):
    os.makedirs(log_dir, exist_ok=True)


def setup_logging():
    root_logger = logging.getLogger()

    # Запобігаємо дублюванню обробників
    if root_logger.handlers:
        return

    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    log_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    file_handler = RotatingFileHandler(
        f"{log_dir}/optifood.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(log_formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    # Приглушуємо шумні бібліотеки незалежно від загального LOG_LEVEL
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.INFO)
    logging.getLogger("openai").setLevel(logging.INFO)
    logging.getLogger("aiogram").setLevel(logging.INFO)
    logging.getLogger("sentry_sdk").setLevel(logging.WARNING)


setup_logging()
logger = logging.getLogger(__name__)


def before_send(event, hint):
    if "exc_info" in hint:
        exc_type, exc_value, tb = hint["exc_info"]
        if isinstance(exc_value, HTTPException) and exc_value.status_code == 404:
            return None
    return event


if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        traces_sample_rate=1.0,
        before_send=before_send,
    )

# ── ІНІЦІАЛІЗАЦІЯ БОТА ТА FSM ──────────────────────────────────────────────
bot = Bot(
    token=settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
# redis_fsm: окремий клієнт без decode_responses — вимога aiogram RedisStorage.
# Байтові відповіді потрібні для внутрішньої серіалізації FSM-стану.
redis_fsm = Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0)

# redis: єдиний клієнт з decode_responses=True для всього api-процесу.
# Використовується: AntiSpamMiddleware, QuotaMiddleware, FoodCache,
# RedisEmbeddingCache, listen_task_results (Pub/Sub).
# Конструюється тут — у Composition Root — а не при імпорті модуля.
redis = Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0, decode_responses=True
)

storage = RedisStorage(
    redis=redis_fsm,
    state_ttl=timedelta(hours=2),
    data_ttl=timedelta(hours=2),
)
dp = Dispatcher(storage=storage)

# ── COMPOSITION ROOT ────────────────────────────────────────────────────────
# UoW-фабрика: конкретний UnitOfWork зв'язується з AsyncSessionLocal тут,
# у єдиному місці в системі. Middleware та хендлери отримують лише IUnitOfWork.
_uow_factory = partial(UnitOfWork, AsyncSessionLocal)

_service_registry = {
    "meal_service": MealService,
    "user_service": UserService,
    "analytics_service": AnalyticsService,
}

# ── РЕЄСТРАЦІЯ МІДЛВАРІВ ────────────────────────────────────────────────────

# Для текстових повідомлень (Message)
# ПОРЯДОК РЕЄСТРАЦІЇ КРИТИЧНИЙ: aiogram виконує outer_middleware у порядку реєстрації.
# AntiSpamMiddleware МУСИТЬ бути першим — він відкидає спам до будь-яких DB-звернень.
# UserContextMiddleware відкриває UoW та робить SELECT — це дорога операція,
# яку не варто виконувати для заблокованих користувачів.
#
# Стек виконання (outer → inner):
#   AntiSpamMiddleware → UserContextMiddleware → i18n → QuotaMiddleware → handler
dp.message.outer_middleware(AntiSpamMiddleware(redis=redis))
dp.message.outer_middleware(
    UserContextMiddleware(
        uow_factory=_uow_factory,
        service_registry=_service_registry,
    )
)

# Локалізація
i18n_middleware = I18nMiddleware(
    core=settings.i18n_core,
    default_locale=settings.DEFAULT_LOCALE,
)
i18n_middleware.setup(dispatcher=dp)

dp.message.middleware(QuotaMiddleware(redis=redis))

# Для кнопок (CallbackQuery)
dp.callback_query.outer_middleware(
    UserContextMiddleware(
        uow_factory=_uow_factory,
        service_registry=_service_registry,
    )
)

# ── РЕЄСТРАЦІЯ РОУТЕРІВ ─────────────────────────────────────────────────────
dp.include_router(errors_router)
dp.include_router(admin_router)
dp.include_router(common_router)
dp.include_router(food_router)

# ── FASTAPI LIFESPAN ТА WEBHOOK ─────────────────────────────────────────────
listener_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global listener_task

    # 1. Запускаємо брокер
    await broker.startup()

    # 2. Ініціалізуємо інфраструктуру ТІЛЬКИ ПІСЛЯ готовності брокера
    from app.infrastructure.task_queue.taskiq_queue import TaskIQAdapter
    from app.infrastructure.storage.local_media import LocalMediaStorage
    from app.core.services.media_service import MediaService

    # Composition Root: створюємо інстанс MediaService з конкретною реалізацією.
    # Singleton усунено — екземпляр передається через workflow_data,
    # а не зберігається у ClassVar. Заміна на S3 — лише LocalMediaStorage().
    media_service = MediaService(LocalMediaStorage())

    task_queue_adapter = TaskIQAdapter()
    dp.workflow_data.update({
        "task_queue": task_queue_adapter,
        "media_service": media_service,
    })

    # 3. Запускаємо фоновий процес Pub/Sub
    listener_task = asyncio.create_task(listen_task_results(bot, storage, redis))

    def task_done_callback(t: asyncio.Task):
        try:
            t.result()
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Background task failed: {e}")

    listener_task.add_done_callback(task_done_callback)

    webhook_url = f"{settings.WEBHOOK_URL}{settings.WEBHOOK_PATH}"
    logger.info(f"Setting webhook to {webhook_url}")

    for attempt in range(1, 6):
        try:
            await bot.set_webhook(
                url=webhook_url,
                allowed_updates=dp.resolve_used_update_types(),
                drop_pending_updates=True,
            )
            logger.info(f"Webhook registered successfully (attempt {attempt}/5)")
            break
        except Exception as e:
            if attempt < 5:
                wait = attempt * 2
                logger.warning(
                    f"Webhook attempt {attempt}/5 failed: {e}. Retrying in {wait}s..."
                )
                await asyncio.sleep(wait)
            else:
                logger.error("All 5 webhook attempts failed. Aborting startup.")
            raise

    await dp.emit_startup(dispatcher=dp, bot=bot)

    yield

    logger.info("Closing sessions and removing webhook")
    await dp.emit_shutdown(dispatcher=dp, bot=bot)
    await bot.delete_webhook(drop_pending_updates=True)

    if listener_task:
        listener_task.cancel()
        try:
            await listener_task
        except asyncio.CancelledError:
            pass
        finally:
            listener_task = None

    await bot.session.close()
    await redis_fsm.close()
    await redis.close()
    await broker.shutdown()


app = FastAPI(lifespan=lifespan, title="OptiFood AI API")


@app.post(settings.WEBHOOK_PATH)
async def telegram_webhook(request: Request):
    try:
        update_data = await request.json()
        update = Update(**update_data)
        await dp.feed_update(bot, update)
    except Exception as e:
        logger.error(f"КРИТИЧНА ПОМИЛКА WEBHOOK: {e}", exc_info=True)
        if settings.SENTRY_DSN:
            sentry_sdk.capture_exception(e)
    return {"ok": True}
