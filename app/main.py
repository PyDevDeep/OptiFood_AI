import logging
from contextlib import asynccontextmanager
from datetime import timedelta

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
from app.bot.middlewares.db import DbSessionMiddleware
from app.config import settings
from app.worker.celery_app import celery_app

# Налаштування логування
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Приглушуємо системні логі
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("aiogram").setLevel(logging.INFO)

logger = logging.getLogger(__name__)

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
    core=settings.i18n_core,  # Тепер це з config
    default_locale="uk",  # Не забудь, це важливо для дефолтної мови
)
i18n_middleware.setup(dispatcher=dp)
# ---------------------------------

# Реєстрація Middleware та роутерів
dp.message.middleware(i18n_middleware)
dp.update.middleware(DbSessionMiddleware())
dp.include_router(common_router)
dp.include_router(food_router)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Керує життєвим циклом додатка: Webhook та Redis Pool."""
    # STARTUP
    webhook_url = f"{settings.WEBHOOK_URL}{settings.WEBHOOK_PATH}"
    logger.info(f"Setting webhook to {webhook_url}")

    await bot.set_webhook(
        url=webhook_url,
        allowed_updates=dp.resolve_used_update_types(),
        drop_pending_updates=True,
    )

    # Обов'язково передаємо bot у контекст
    await dp.emit_startup(dispatcher=dp, bot=bot)

    yield

    # SHUTDOWN
    logger.info("Closing sessions and removing webhook")

    # Симетричне закриття диспетчера ДО закриття сесії бота
    await dp.emit_shutdown(dispatcher=dp, bot=bot)
    await bot.delete_webhook(drop_pending_updates=True)
    await bot.session.close()
    await redis_fsm.close()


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

    # Завжди повертаємо 200 OK, щоб Telegram не повторював відправку "отруєних" апдейтів
    return {"ok": True}
