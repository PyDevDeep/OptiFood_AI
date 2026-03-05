import logging
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import Update
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI, Request
from redis.asyncio import Redis

from app.bot.handlers.common import router as common_router
from app.bot.handlers.food import router as food_router
from app.bot.middlewares.db import DbSessionMiddleware
from app.config import settings

# Твоє базове налаштування логування (встановлює глобальний рівень для всього проєкту)
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Точково "приглушуємо" надто балакучі бібліотеки до рівня WARNING або INFO,
# незалежно від того, який рівень стоїть у settings.LOG_LEVEL
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)

# Якщо використовуєш aiogram для Telegram, його теж краще тримати на INFO
logging.getLogger("aiogram").setLevel(logging.INFO)
# ============================

# Твій логер для поточного файлу (він успадкує рівень із settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

# Ініціалізація бота та диспетчера
# Використовуємо get_secret_value(), бо токен обгорнуто в SecretStr у config.py
bot = Bot(
    token=settings.TELEGRAM_BOT_TOKEN.get_secret_value(),
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
# Ініціалізуємо підключення до Redis для збереження станів (FSM)
redis_fsm = Redis(host="localhost", port=6379, db=0)
storage = RedisStorage(redis=redis_fsm)

# Передаємо storage у Dispatcher
dp = Dispatcher(storage=storage)
# РЕЄСТРУЄМО MIDDLEWARE ТА ХЕНДЛЕРИ ТУТ:
dp.update.middleware(DbSessionMiddleware())
dp.include_router(common_router)
dp.include_router(food_router)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Життєвий цикл FastAPI додатку. Керує підключенням бота та чергами."""
    # STARTUP: Виконується при запуску сервера
    webhook_url = f"{settings.WEBHOOK_URL}{settings.WEBHOOK_PATH}"
    logger.info(f"Setting webhook to {webhook_url}")

    await bot.set_webhook(
        url=webhook_url,
        allowed_updates=dp.resolve_used_update_types(),
        drop_pending_updates=True,
    )

    # ДОДАНО: Ініціалізація пулу підключень ARQ до Redis
    # Беремо налаштування хосту (в ідеалі потім винести в settings)
    redis_pool = await create_pool(RedisSettings(host="localhost", port=6379))

    # ДОДАНО: Передаємо пул в диспетчер aiogram, щоб він був доступний у хендлерах як аргумент
    dp["arq_pool"] = redis_pool

    yield

    # SHUTDOWN: Виконується при зупинці сервера
    logger.info("Removing webhook and closing bot session")
    await bot.delete_webhook(drop_pending_updates=True)
    await bot.session.close()

    # ДОДАНО: Коректно закриваємо з'єднання з Redis
    await redis_pool.close()


# Ініціалізація FastAPI
app = FastAPI(lifespan=lifespan, title="OptiFood AI API")


@app.post(settings.WEBHOOK_PATH)
async def telegram_webhook(request: Request):
    """Ендпоінт, куди Telegram буде надсилати всі оновлення."""
    # Отримуємо JSON з запиту
    update_data = await request.json()

    # Конвертуємо JSON у об'єкт Update від aiogram
    update = Update(**update_data)

    # Передаємо оновлення в диспетчер aiogram на обробку
    await dp.feed_update(bot=bot, update=update)

    return {"status": "ok"}


@app.get("/")
async def health_check():
    """Простий ендпоінт для перевірки, чи працює сервер."""
    return {"status": "healthy", "bot": "running"}
