from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import User

# Створюємо роутер для спільних команд
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession):
    """
    Обробник команди /start.
    Перевіряє, чи є юзер в базі, і якщо ні — реєструє його.
    """
    # Гарантуємо, що відправник існує (для приватних повідомлень це завжди так)
    assert message.from_user is not None, "Message must have a sender (from_user)"

    # 1. Шукаємо користувача за його telegram_id
    result = await session.execute(
        select(User).where(User.telegram_id == message.from_user.id)
    )
    user = result.scalar_one_or_none()

    # 2. Якщо це новий користувач — додаємо його в таблицю
    if not user:
        user = User(
            telegram_id=message.from_user.id,
        )
        session.add(user)
        await session.commit()  # Зберігаємо зміни фізично в БД

    text = (
        "👋 <b>Привіт! Я твій OptiFood AI помічник.</b>\n\n"
        "🍏 Надішли мені фото етикетки, фото страви або просто напиши текстом, що ти з'їв "
        "(наприклад: <i>2 яйця і 150г гречки</i>)."
    )
    await message.answer(text)
