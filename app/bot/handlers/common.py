from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.states.settings import SettingsState
from app.core.services.analytics_service import AnalyticsService
from app.core.services.user_service import UserService

# Створюємо роутер для спільних команд
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession):
    """Реєстрація користувача та вітальне повідомлення."""
    if not message.from_user:
        return

    # Використовуємо UserService для отримання або створення профілю [cite: 108-110]
    user, is_new = await UserService.get_or_create_user(message.from_user.id, session)

    text = (
        "👋 <b>Привіт! Я твій OptiFood AI помічник.</b>\n\n"
        "🍏 Надішли мені фото етикетки або просто напиши, що ти з'їв.\n"
        "📊 Натисни /log, щоб подивитися свою статистику за сьогодні."
    )
    await message.answer(text)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    """Глобальне скасування будь-якого активного стану FSM."""
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("🤷‍♂️ Немає активних процесів для скасування.")
        return

    await state.clear()
    await message.answer(
        "🚫 <b>Дію скасовано.</b>\nМожеш відправити нове фото або текст.",
        reply_markup=None,  # Очищаємо клавіатури, якщо вони були
    )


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
    """Обробка введення цілі калорій."""
    if not message.text or not message.from_user:
        return

    try:
        goal = int(message.text.strip())
        if goal < 500 or goal > 10000:
            raise ValueError
    except ValueError:
        return await message.answer(
            "❌ Будь ласка, введи реальне число калорій (від 500 до 10000)."
        )

    # Оновлення цілі через UserService [cite: 110-111]
    success = await UserService.update_calorie_goal(message.from_user.id, goal, session)

    if success:
        await message.answer(
            f"✅ Твою денну норму успішно встановлено: <b>{goal} ккал</b>!"
        )
    else:
        await message.answer("❌ Виникла помилка. Спробуй спочатку натиснути /start.")

    await state.clear()


@router.message(Command("log"))
async def cmd_log(message: Message, session: AsyncSession):
    """Виводить статистику за день, використовуючи AnalyticsService."""
    if not message.from_user:
        return

    # Тепер викликаємо винесений AnalyticsService
    stats = await AnalyticsService.get_daily_statistics(message.from_user.id, session)

    if not stats:
        return await message.answer(
            "❌ Я не знайшов тебе у базі. Будь ласка, натисни /start."
        )

    if not stats["has_meals"]:
        return await message.answer(
            "🍽 <b>Сьогодні ти ще нічого не записував.</b>\nНадішли мені опис їжі або фото!"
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
