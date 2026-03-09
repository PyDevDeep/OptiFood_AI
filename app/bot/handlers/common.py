from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_i18n import I18nContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.states.settings import SettingsState
from app.core.services.analytics_service import AnalyticsService
from app.core.services.user_service import UserService
from app.utils.formatter import TelegramFormatter

# Створюємо роутер для спільних команд
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, i18n: I18nContext):
    """Реєстрація користувача та вітальне повідомлення."""
    if not message.from_user:
        return

    user, is_new = await UserService.get_or_create_user(message.from_user.id, session)

    # I18nContext автоматично визначив мову користувача і підставив переклад!
    await message.answer(i18n.get("start-welcome"))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, i18n: I18nContext):
    """Глобальне скасування будь-якого активного стану FSM."""
    current_state = await state.get_state()
    if current_state is None:
        await message.answer(i18n.get("cancel-no-active"))
        return
    await state.clear()
    await message.answer(i18n.get("cancel-success"), reply_markup=None)


@router.message(Command("settings"))
async def cmd_settings(message: Message, state: FSMContext, i18n: I18nContext):
    """Запускає процес налаштування цілей користувача."""
    await state.set_state(SettingsState.waiting_for_calorie_goal)
    await message.answer(i18n.get("settings-prompt"))


@router.message(SettingsState.waiting_for_calorie_goal)
async def process_calorie_goal(
    message: Message, state: FSMContext, session: AsyncSession, i18n: I18nContext
):
    if not message.text or not message.from_user:
        return

    try:
        goal = int(message.text.strip())
        success = await UserService.update_calorie_goal(
            message.from_user.id, goal, session
        )
    except ValueError:
        # Сервіс відкинув значення
        return await message.answer(i18n.get("settings-invalid-goal"))

    if success:
        await message.answer(i18n.get("settings-success", goal=goal))
    else:
        await message.answer(i18n.get("settings-error"))

    await state.clear()


@router.message(Command("log"))
async def cmd_log(message: Message, session: AsyncSession, i18n: I18nContext):
    """Виводить статистику за день, використовуючи AnalyticsService."""
    if not message.from_user:
        return
    stats = await AnalyticsService.get_daily_statistics(message.from_user.id, session)

    if not stats:
        return await message.answer(i18n.get("log-user-not-found"))
    if not stats["has_meals"]:
        return await message.answer(i18n.get("log-no-meals"))
    ui_progress_bar = TelegramFormatter.generate_progress_bar(stats["percent"])

    await message.answer(
        i18n.get(
            "log-stats",
            date=stats["date_str"],
            progress=ui_progress_bar,
            percent=stats["percent"],
            total_cal=stats["total_cal"],
            goal=stats["goal"],
            left_cal=stats["left_cal"],
            total_prot=stats["total_prot"],
            total_fat=stats["total_fat"],
            total_carb=stats["total_carb"],
        )
    )
