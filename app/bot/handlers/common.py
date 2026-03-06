from datetime import datetime, time
from zoneinfo import ZoneInfo

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.states.settings import SettingsState
from app.core.services.user_service import UserService
from app.infrastructure.database import session
from app.infrastructure.database.models import Meal, User

# Створюємо роутер для спільних команд
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession):
    if not message.from_user:
        return

    # Вся логіка роботи з БД перенесена в UserService
    user, is_new = await UserService.get_or_create_user(message.from_user.id, session)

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
    if not message.text or not message.from_user:
        return

    try:
        goal = int(message.text.strip())
        if goal < 500 or goal > 20000:
            raise ValueError
    except ValueError:
        return await message.answer(
            "❌ Будь ласка, введи реальне число калорій (наприклад: 2000)."
        )

    # Делегуємо оновлення сервісу
    success = await UserService.update_calorie_goal(message.from_user.id, goal, session)

    if success:
        await message.answer(
            f"✅ Твою денну норму успішно встановлено: <b>{goal} ккал</b>!"
        )
    else:
        await message.answer(
            "❌ Виникла помилка при збереженні (можливо, ти не зареєстрований)."
        )

    await state.clear()


@router.message(Command("log"))
async def cmd_log(message: Message, session: AsyncSession):
    if not message.from_user:
        return

    # Запитуємо готову агреговану статистику
    from app.core.services.analytics_service import AnalyticsService
    stats = await AnalyticsService.get_daily_statistics(message.from_user.id, session)

    if not stats:
        return await message.answer(
            "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start для реєстрації."
        )

    if not stats["has_meals"]:
        return await message.answer(
            "🍽 <b>Сьогодні ти ще нічого не записував.</b>\nНадішли мені фото своєї їжі!"
        )

    text = (
        f"📊 <b>Твоя статистика за сьогодні ({stats['date_str']}):</b>\n\n"
        f"🎯 <b>Прогрес:</b> [{stats['progress_bar']}] {stats['percent']}%\n"
        f"🔥 <b>Калорії:</b> {stats['total_cal']} / {stats['goal']} ккал\n"
        f"🍽 <b>Залишилось:</b> {stats['left_cal']} ккал\n\n"
        f"🥩 <b>Білки:</b> {stats['total_prot']} г\n"
        f"🧈 <b>Жири:</b> {stats['total_fat']} г\n"
        f"🍞 <b>Вуглеводи:</b> {stats['total_carb']} г"
    )

    await message.answer(text)
