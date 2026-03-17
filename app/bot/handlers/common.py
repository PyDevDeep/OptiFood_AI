import logging

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_i18n import I18nContext

from app.bot.states.settings import SettingsState
from app.core.constants import MAX_CALORIE_GOAL, MIN_CALORIE_GOAL
from app.core.exceptions import DomainError
from app.core.services.analytics_service import AnalyticsService
from app.core.services.user_service import UserService
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.utils.formatter import TelegramFormatter

# Створюємо роутер для спільних команд
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, i18n: I18nContext):
    """Обробка команди /start. Без ін'єкцій сесії."""
    await state.clear()
    if not message.from_user:
        return

    user_data = {
        "id": message.from_user.id,
        "username": message.from_user.username,
        "first_name": message.from_user.first_name,
        "language_code": message.from_user.language_code,
    }
    # I18nContext автоматично визначив мову користувача і підставив переклад!
    async with UnitOfWork(AsyncSessionLocal) as uow:
        user_dto, is_new = await UserService.get_or_create_user(uow, user_data)

    if is_new:
        await message.answer(i18n.get("start-welcome-new"))
    else:
        await message.answer(i18n.get("start-welcome-back"))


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
async def process_calorie_goal(message: Message, state: FSMContext, i18n: I18nContext):
    if not message.text or not message.from_user:
        return
    if message.text.startswith("/"):
        await state.clear()
        return await message.answer(
            i18n.get("settings-error")
        )  # Або додай i18n ключ "action-canceled"

    try:
        goal = int(message.text.strip())
        # Валідація на рівні контролера (хендлера) до походу в БД
        if goal < MIN_CALORIE_GOAL or goal > MAX_CALORIE_GOAL:
            raise ValueError
    except ValueError:
        return await message.answer(i18n.get("settings-invalid-goal"))

    try:
        async with UnitOfWork(AsyncSessionLocal) as uow:
            await UserService.update_calorie_goal(uow, message.from_user.id, goal)
        await message.answer(i18n.get("settings-success", goal=goal))
        await state.clear()
    except DomainError as e:
        if str(e) == "invalid_goal":
            await message.answer(i18n.get("settings-invalid-goal"))
        else:
            await message.answer(i18n.get("settings-error"))
        await state.clear()  # Скидаємо при відмові бізнес-логіки
    except Exception as e:
        await (
            state.clear()
        )  # Запобігаємо нескінченному зависанню при збоях інфраструктури
        raise e


@router.message(Command("log"))
async def cmd_log(message: Message, i18n: I18nContext):
    """Виводить статистику за день, використовуючи AnalyticsService."""
    if not message.from_user:
        return

    try:
        async with UnitOfWork(AsyncSessionLocal) as uow:
            stats = await AnalyticsService.get_daily_statistics(
                uow, message.from_user.id
            )
    except DomainError:
        return await message.answer(i18n.get("log-user-not-found"))

    if not stats.get("has_meals"):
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
