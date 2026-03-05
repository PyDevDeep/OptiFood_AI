from datetime import datetime, time
from zoneinfo import ZoneInfo

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.states.settings import SettingsState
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


@router.message(Command("settings"))
async def cmd_settings(message: Message, state: FSMContext):
    """Запускає процес налаштування цілей користувача."""
    await state.set_state(SettingsState.waiting_for_calorie_goal)
    await message.answer(
        "🎯 <b>Налаштування цілей</b>\n\nВведи свою денну норму калорій (наприклад: 2000):"
    )


@router.message(SettingsState.waiting_for_calorie_goal)
async def process_calorie_goal(
    message: Message, state: FSMContext, session: AsyncSession
):
    """Обробляє введену норму калорій та зберігає в БД."""
    if not message.text or not message.from_user:
        return

    try:
        goal = int(message.text.strip())
        # Піднімаємо верхній ліміт до 20 000 ккал для професійних спортсменів
        if goal < 500 or goal > 20000:
            raise ValueError
    except ValueError:
        await message.answer(
            "❌ Будь ласка, введи реальне число калорій (наприклад: 2000)."
        )
        return

    # Оновлюємо значення в базі
    user_stmt = select(User).where(User.telegram_id == message.from_user.id)
    db_user = (await session.execute(user_stmt)).scalar_one_or_none()

    if db_user:
        db_user.daily_calorie_goal = goal
        try:
            await session.commit()
            await message.answer(
                f"✅ Твою денну норму успішно встановлено: <b>{goal} ккал</b>!"
            )
        except Exception:
            await session.rollback()
            await message.answer("❌ Виникла помилка при збереженні. Спробуй пізніше.")

    await state.clear()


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

    # ДОДАНО: Розрахунок прогрес-бару
    goal = db_user.daily_calorie_goal
    percent = min(int((total_cal / goal) * 100), 100) if goal > 0 else 0
    filled_blocks = int((percent / 100) * 10)
    progress_bar = "█" * filled_blocks + "░" * (10 - filled_blocks)

    left_cal = max(0, goal - total_cal)

    # 5. Формуємо красивий звіт
    text = (
        f"📊 <b>Твоя статистика за сьогодні ({now_local.strftime('%d.%m.%Y')}):</b>\n\n"
        f"🎯 <b>Прогрес:</b> [{progress_bar}] {percent}%\n"
        f"🔥 <b>Калорії:</b> {round(total_cal, 1)} / {goal} ккал\n"
        f"🍽 <b>Залишилось:</b> {round(left_cal, 1)} ккал\n\n"
        f"🥩 <b>Білки:</b> {round(total_prot, 1)} г\n"
        f"🧈 <b>Жири:</b> {round(total_fat, 1)} г\n"
        f"🍞 <b>Вуглеводи:</b> {round(total_carb, 1)} г"
    )

    await message.answer(text)
