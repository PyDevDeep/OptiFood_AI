import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import timedelta

import sentry_sdk
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import Update
from aiogram_i18n import I18nMiddleware
from fastapi import FastAPI, Request
from redis.asyncio import Redis

from app.bot.handlers.common import router as common_router
from app.bot.handlers.food import router as food_router
from app.bot.pubsub import listen_task_results
from app.config import settings
from app.worker.broker import broker

# Налаштування логування
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Приглушуємо системні логі
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("aiogram").setLevel(logging.INFO)

logger = logging.getLogger(__name__)
# --- ДОДАНО: Ініціалізація Sentry ---
if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        # Для розробки 1.0 (100% трейсів). Для продакшену варто зменшити (напр. 0.1)
        traces_sample_rate=1.0,
    )
# Ініціалізація бота та сховища FSM
bot = Bot(
    token=settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
redis_fsm = Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, db=0)
storage = RedisStorage(
    redis=redis_fsm,
    state_ttl=timedelta(hours=2),  # Стан FSM скинеться через 2 години
    data_ttl=timedelta(
        hours=2
    ),  # Усі дані стану (наприклад, product_info) також видаляться
)

dp = Dispatcher(storage=storage)

# --- ДОДАНО: Налаштування i18n ---
i18n_middleware = I18nMiddleware(
    core=settings.i18n_core,
    default_locale="uk",
)
i18n_middleware.setup(dispatcher=dp)
# ---------------------------------

# Реєстрація Middleware та роутерів
dp.include_router(common_router)
dp.include_router(food_router)


listener_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Керує життєвим циклом додатка: Webhook, Redis Pool, TaskIQ та Pub/Sub."""
    global listener_task

    # STARTUP
    await broker.startup()

    # Запуск Consumer'а у фоновому режимі (передаємо вже створені об'єкти)
    listener_task = asyncio.create_task(listen_task_results(bot, storage))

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

    await bot.set_webhook(
        url=webhook_url,
        allowed_updates=dp.resolve_used_update_types(),
        drop_pending_updates=True,
    )
    await dp.emit_startup(dispatcher=dp, bot=bot)

    yield

    # SHUTDOWN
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
    await broker.shutdown()


app = FastAPI(lifespan=lifespan, title="OptiFood AI API")


@app.post(settings.WEBHOOK_PATH)
async def telegram_webhook(request: Request):
    """
    Реальна обробка вхідних повідомлень від Telegram.
    Жодних заглушок.
    """
    try:
        update_data = await request.json()
        update = Update(**update_data)

        # Передаємо апдейт у диспетчер aiogram
        await dp.feed_update(bot, update)

    except Exception as e:
        # Жорстке логування критичних збоїв парсингу або маршрутизації
        logger.error(f"КРИТИЧНА ПОМИЛКА WEBHOOK: {e}", exc_info=True)
        # Ручне відправлення помилки в Sentry
        if settings.SENTRY_DSN:
            sentry_sdk.capture_exception(e)

    # Завжди повертаємо 200 OK, щоб Telegram не повторював відправку "отруєних" апдейтів
    return {"ok": True}
