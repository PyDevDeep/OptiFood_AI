import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import partial
import sentry_sdk
from sentry_sdk.types import Event, Hint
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
from app.bot.middlewares.i18n import UserLanguageManager
from app.bot.middlewares.onboarding import OnboardingMiddleware
from app.bot.middlewares.throttling import AntiSpamMiddleware, QuotaMiddleware
from app.bot.middlewares.user_context import ServiceFactory, UserContextMiddleware
from app.bot.pubsub import listen_task_results
from app.config import settings
from app.core.logger import configure_logging
from app.core.services.analytics_service import AnalyticsService
from app.core.services.nutrition_service import MealService
from app.core.services.user_service import UserService
from app.infrastructure.cache.redis_client import (
    RedisPubSubSubscriber,
    RedisQuotaTracker,
    RedisRateLimiter,
)
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.worker.broker import broker

# Configure logging immediately at import time
configure_logging(process_type="api")
logger = logging.getLogger(__name__)


def before_send(event: Event, hint: Hint) -> Event | None:
    if "exc_info" in hint:
        _, exc_value, _ = hint["exc_info"]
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

# ── BOT AND FSM INITIALIZATION ─────────────────────────────────────────────
bot = Bot(
    token=settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
# Separate Redis client without decode_responses — required by aiogram RedisStorage.
# Byte responses are needed for internal FSM state serialization.
redis_fsm = Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0)

# Single Redis client with decode_responses=True for the entire API process.
# Used by: AntiSpamMiddleware, QuotaMiddleware, FoodCache,
# RedisEmbeddingCache, listen_task_results (Pub/Sub).
# Constructed here in the Composition Root, not at module import time.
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
# UoW factory: concrete UnitOfWork is bound to AsyncSessionLocal here,
# at the single point of assembly. Middleware and handlers receive only IUnitOfWork.
_uow_factory = partial(UnitOfWork, AsyncSessionLocal)

_service_registry: dict[str, ServiceFactory] = {
    "meal_service": MealService,
    "user_service": UserService,
    "analytics_service": AnalyticsService,
}
# ── MIDDLEWARE REGISTRATION ──────────────────────────────────────────────────

# ── EXECUTION STACK (outer → inner) ──────────────────────────────────────────
# dp.update:  AntiSpam → UserContext → I18n (reads user.language_code from data)
# dp.message: Onboarding → Quota → handler
# dp.callback_query: Onboarding → handler
#
# IMPORTANT: I18nMiddleware must be registered via dp.update.outer_middleware AFTER
# UserContextMiddleware — only then data["user"] exists in get_locale().
# setup(dp) does the same but does not guarantee order relative to other dp.update
# middleware, so we register manually.

_user_context_mw = UserContextMiddleware(
    uow_factory=_uow_factory,
    service_registry=_service_registry,
)
_i18n_mw = I18nMiddleware(
    core=settings.i18n_core,
    manager=UserLanguageManager(),
    default_locale=settings.DEFAULT_LOCALE,
)
_i18n_mw.setup(dp)
# Initialize infrastructure adapters
rate_limiter = RedisRateLimiter(redis_client=redis)
quota_tracker = RedisQuotaTracker(redis_client=redis)
# dp.update runs for ALL update types (message, callback, etc.)
# Register middlewares with correct dependencies
dp.update.outer_middleware(AntiSpamMiddleware(rate_limiter=rate_limiter))
dp.update.outer_middleware(_user_context_mw)
dp.update.outer_middleware(_i18n_mw)

dp.message.middleware(OnboardingMiddleware())
dp.message.middleware(QuotaMiddleware(quota_tracker=quota_tracker))

dp.callback_query.middleware(OnboardingMiddleware())
# ── ROUTER REGISTRATION ──────────────────────────────────────────────────────
dp.include_router(errors_router)
dp.include_router(admin_router)
dp.include_router(common_router)
dp.include_router(food_router)

# ── FASTAPI LIFESPAN AND WEBHOOK ────────────────────────────────────────────
listener_task: asyncio.Task[None] | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global listener_task

    # 1. Start the broker
    await broker.startup()

    # 2. Initialize infrastructure ONLY AFTER the broker is ready
    from app.core.services.media_service import MediaService
    from app.infrastructure.storage.local_media import LocalMediaStorage
    from app.infrastructure.task_queue.taskiq_queue import TaskIQAdapter

    # Composition Root: create MediaService instance with concrete implementation.
    # Singleton removed — instance is passed via workflow_data,
    # not stored in ClassVar. To switch to S3, replace only LocalMediaStorage().
    media_service = MediaService(LocalMediaStorage())

    task_queue_adapter = TaskIQAdapter()
    dp.workflow_data.update(
        {
            "task_queue": task_queue_adapter,
            "media_service": media_service,
        }
    )

    # 3. Start the Pub/Sub background listener
    pubsub_subscriber = RedisPubSubSubscriber(redis_client=redis)
    listener_task = asyncio.create_task(
        listen_task_results(bot, storage, pubsub_subscriber)
    )

    def task_done_callback(t: asyncio.Task[None]) -> None:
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
        logger.error(f"CRITICAL WEBHOOK ERROR: {e}", exc_info=True)
        if settings.SENTRY_DSN:
            sentry_sdk.capture_exception(e)
    return {"ok": True}
