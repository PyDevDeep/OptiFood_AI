import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from aiogram import Bot, Dispatcher, types
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart

# TODO: Згодом ми винесемо ці дані у app/config/settings.py
BOT_TOKEN = "YOUR_BOT_TOKEN"  # Токен вашого бота, отриманий від BotFather
WEBHOOK_URL = "https://your-webhook-url.com"  # URL вашого сервера (наприклад, через ngrok для локальної розробки)
WEBHOOK_PATH = "/webhook"

# Ініціалізація бота та диспетчера
# Використовуємо DefaultBotProperties для налаштування HTML-форматування за замовчуванням
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer("Привіт! Я FoodBot. Зв'язок із локальним сервером встановлено успішно! 🚀")

# Налаштування логування
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(name)s - %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan manager для FastAPI.
    Виконується при старті та зупинці сервера.
    """
    logger.info("Запуск програми. Встановлення Webhook...")
    # Реєструємо вебхук у Telegram
    await bot.set_webhook(
        url=f"{WEBHOOK_URL}{WEBHOOK_PATH}",
        allowed_updates=dp.resolve_used_update_types(),
        drop_pending_updates=True # Пропускаємо старі повідомлення при перезапуску
    )
    
    yield  # Тут працює наш додаток
    
    logger.info("Зупинка програми. Видалення Webhook...")
    # Видаляємо вебхук та закриваємо сесію при вимкненні
    await bot.delete_webhook()
    await bot.session.close()

# Ініціалізація FastAPI
app = FastAPI(lifespan=lifespan, title="FoodBot API", version="1.0.0")

@app.post(WEBHOOK_PATH)
async def bot_webhook(request: Request):
    """
    Endpoint для отримання оновлень від Telegram.
    FastAPI приймає JSON і передає його в aiogram Dispatcher.
    """
    update_data = await request.json()
    update = types.Update(**update_data)
    
    # Передаємо оновлення в aiogram для обробки
    await dp.feed_update(bot=bot, update=update)
    
    # Повертаємо 200 OK, щоб Telegram зрозумів, що ми отримали повідомлення
    return {"status": "ok"}

@app.get("/")
async def health_check():
    """Простий endpoint для перевірки стану сервера."""
    return {"status": "healthy", "service": "FoodBot Orchestrator"}