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
    # 1. Перевірка відправника (замість assert)
    user_tg = message.from_user
    if not user_tg:
        # Якщо повідомлення чомусь без юзера (наприклад, з каналу), просто ігноруємо
        return

    # 2. Шукаємо користувача
    result = await session.execute(select(User).where(User.telegram_id == user_tg.id))
    user = result.scalar_one_or_none()

    # 3. Реєстрація нового користувача
    if not user:
        user = User(telegram_id=user_tg.id)
        session.add(user)
        try:
            await session.commit()
        except Exception:
            await session.rollback()
            await message.answer("Виникла помилка при реєстрації. Спробуйте пізніше.")
            return

    text = (
        "👋 <b>Привіт! Я твій OptiFood AI помічник.</b>\n\n"
        "🍏 Надішли мені фото етикетки або просто напиши, що ти з'їв."
    )
    await message.answer(text)
