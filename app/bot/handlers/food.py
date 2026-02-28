import io

from aiogram import Bot, F, Router
from aiogram.types import Message

from app.core.skills.barcode import detect_barcode

# Створюємо роутер для обробки їжі
router = Router()


@router.message(F.photo)
async def handle_food_photo(message: Message, bot: Bot):
    """
    Обробник для фотографій.
    Level 1: Спроба знайти штрих-код без використання AI.
    """
    # Гарантуємо, що фото існує (адже ми відфільтрували через F.photo)
    assert message.photo is not None, "Message must contain a photo"

    # Telegram створює масив фотографій різних розмірів. Останній елемент [-1] — це оригінал (найкраща якість)
    photo = message.photo[-1]

    # Показуємо користувачу статус "друкує...", щоб він розумів, що бот працює
    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    # Завантажуємо фото в оперативну пам'ять (BytesIO), щоб не засмічувати жорсткий диск
    file_in_memory = io.BytesIO()

    # Завантажуємо файл через бота
    await bot.download(photo, destination=file_in_memory)

    # Отримуємо сирі байти зображення
    image_bytes = file_in_memory.getvalue()

    # Викликаємо наш "скіл" розпізнавання штрих-кодів
    barcode = detect_barcode(image_bytes)

    # Перевіряємо результат
    if barcode:
        text = (
            f"🔍 <b>Знайдено штрих-код:</b> <code>{barcode}</code>\n\n"
            "<i>(Наступним кроком ми навчимо бота шукати цей код у базі даних!)</i>"
        )
        await message.reply(text)
    else:
        text = (
            "Штрих-код не знайдено 🤷‍♂️\n\n"
            "<i>(Тут пізніше включиться OCR та AI для розпізнавання етикетки або страви).</i>"
        )
        await message.reply(text)
