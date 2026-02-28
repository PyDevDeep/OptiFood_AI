from datetime import datetime, time
from zoneinfo import ZoneInfo

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import Meal, User

# Створюємо роутер для спільних команд
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession):
    # 1. Перевірка відправника (замість assert)
    user_tg = message.from_user
    if not user_tg:
        return

    result = await session.execute(select(User).where(User.telegram_id == user_tg.id))
    user = result.scalar_one_or_none()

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
        "🍏 Надішли мені фото етикетки або просто напиши, що ти з'їв.\n"
        "📊 Натисни /log, щоб подивитися свою статистику за сьогодні."
    )
    await message.answer(text)


@router.message(Command("log"))
async def cmd_log(message: Message, session: AsyncSession):
    """
    Обробник команди /log.
    Показує статистику спожитих калорій та макросів за поточний день.
    """
    user_tg = message.from_user
    if not user_tg:
        return

    # 1. Знаходимо користувача
    user_stmt = select(User).where(User.telegram_id == user_tg.id)
    db_user = (await session.execute(user_stmt)).scalar_one_or_none()

    if not db_user:
        await message.answer(
            "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start для реєстрації."
        )
        return

    # 2. Визначаємо межі сьогоднішнього дня за часовим поясом користувача
    user_tz = ZoneInfo(db_user.timezone)  # Беремо пояс юзера з БД
    now_local = datetime.now(user_tz)  # Поточний час у юзера

    # Початок і кінець дня з прив'язкою до часового поясу (timezone-aware)
    start_of_day = datetime.combine(now_local.date(), time.min, tzinfo=user_tz)
    end_of_day = datetime.combine(now_local.date(), time.max, tzinfo=user_tz)

    # 3. Витягуємо всі прийоми їжі за сьогодні
    meals_stmt = select(Meal).where(
        Meal.user_id == db_user.id, Meal.date >= start_of_day, Meal.date <= end_of_day
    )
    meals_result = await session.execute(meals_stmt)
    meals = meals_result.scalars().all()

    # Якщо сьогодні ще нічого не їв
    if not meals:
        await message.answer(
            "🍽 <b>Сьогодні ти ще нічого не записував.</b>\nНадішли мені фото своєї їжі!"
        )
        return

    # 4. Підсумовуємо макроси
    total_cal = sum(m.total_calories for m in meals)
    total_prot = sum(m.total_protein for m in meals)
    total_fat = sum(m.total_fat for m in meals)
    total_carb = sum(m.total_carbs for m in meals)

    # 5. Формуємо красивий звіт
    text = (
        f"📊 <b>Твоя статистика за сьогодні ({now_local.strftime('%d.%m.%Y')}):</b>\n\n"
        f"🔥 <b>Калорії:</b> {round(total_cal, 1)} ккал\n"
        f"🥩 <b>Білки:</b> {round(total_prot, 1)} г\n"
        f"🧈 <b>Жири:</b> {round(total_fat, 1)} г\n"
        f"🍞 <b>Вуглеводи:</b> {round(total_carb, 1)} г\n\n"
        f"<i>Продовжуй в тому ж дусі!</i> 🚀"
    )

    await message.answer(text)
