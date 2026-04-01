from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram_i18n import I18nContext

from app.bot.keyboards.inline import (
    get_daily_log_keyboard,
    get_dashboard_keyboard,
    get_language_keyboard,
    get_settings_keyboard,
    get_start_goal_keyboard,
)
from app.bot.keyboards.reply import get_main_menu
from app.bot.states.settings import SettingsState
from app.config import settings
from app.core.exceptions import DomainError
from app.core.services.analytics_service import AnalyticsService
from app.core.services.nutrition_service import MealService
from app.core.services.user_service import UserService
from app.core.skills.mentor import get_mentor_verdict
from app.schemas.user import UserDTO
from app.utils.formatter import TelegramFormatter

router = Router()


@router.message(CommandStart())
async def cmd_start(
    message: Message, state: FSMContext, i18n: I18nContext, user: UserDTO
):
    """Handle /start command. User is guaranteed to exist, created by middleware."""
    await state.clear()

    # Use the DTO to check onboarding status
    if not user.language_code:
        await message.answer(
            text="🌍 Please select your language / Будь ласка, оберіть мову:",
            reply_markup=get_language_keyboard(),
        )
        return

    await message.answer(
        text=i18n.get("start-welcome"), reply_markup=get_main_menu(i18n.get)
    )


@router.callback_query(F.data.startswith("set_lang_"))
async def process_language_selection(
    callback: CallbackQuery,
    i18n: I18nContext,
    user: UserDTO,
    user_service: UserService,
):
    """Handle language selection and show the main menu."""
    if not callback.data or not isinstance(callback.message, Message):
        await callback.answer()
        return

    lang_code = callback.data.replace("set_lang_", "")
    await user_service.update_language(user.telegram_id, lang_code)
    await i18n.set_locale(lang_code)

    await callback.message.delete()
    await callback.message.answer(
        text=i18n.get("start-welcome"), reply_markup=get_main_menu(i18n.get)
    )
    await callback.message.answer(
        text=i18n.get("start-goal-suggestion"),
        reply_markup=get_start_goal_keyboard(i18n.get, lang_code),
    )
    await callback.answer()


@router.message(F.text.startswith("⚙️"))
async def cmd_settings(message: Message, i18n: I18nContext):
    """Handle the Settings button from the main menu."""
    await message.answer(
        text=i18n.get("settings-menu-text"),
        reply_markup=get_settings_keyboard(i18n.get),
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, i18n: I18nContext):
    """Cancel any active FSM state globally."""
    current_state = await state.get_state()
    if current_state is None:
        await message.answer(i18n.get("cancel-no-active"))
        return
    await state.clear()
    await message.answer(i18n.get("cancel-success"), reply_markup=None)


# ── INLINE BUTTON STUBS (SETTINGS) ──────────────────────────────────────────


@router.callback_query(F.data == "settings_profile")
async def process_settings_profile_stub(callback: CallbackQuery):
    """Stub: My Profile — not yet implemented."""
    await callback.answer(
        "🚧 Розділ 'Мій профіль' знаходиться в розробці. Незабаром тут можна буде змінити цілі.",
        show_alert=True,
    )


@router.callback_query(F.data == "settings_notifications")
async def process_settings_notifications_stub(callback: CallbackQuery):
    """Stub: Notifications — not yet implemented."""
    await callback.answer(
        "🚧 Розділ 'Сповіщення' в розробці. Ви зможете налаштувати нагадування про прийоми їжі.",
        show_alert=True,
    )


@router.message(F.text.startswith("🧠"))
async def cmd_mentor(
    message: Message,
    i18n: I18nContext,
    user: UserDTO,
    analytics_service: AnalyticsService,
):
    """Handle the Mentor/Advice button — fetch daily stats and invoke the AI skill."""
    try:
        stats = await analytics_service.get_statistics(user.telegram_id, period="day")
    except DomainError:
        return await message.answer(i18n.get("history-user-not-found"))

    if not stats.get("has_meals"):
        return await message.answer(i18n.get("history-no-meals"))

    status_msg = await message.answer(i18n.get("mentor-analyzing"))

    # Delegate prompt building to the isolated skill
    advice = await get_mentor_verdict(stats_payload=stats, locale=i18n.locale)

    if not advice:
        return await status_msg.edit_text(i18n.get("mentor-error"))

    await status_msg.edit_text(
        i18n.get(
            "mentor-result",
            verdict=advice.get("verdict", ""),
            cold_truth=advice.get("cold_truth", ""),
            next_step=advice.get("next_step", ""),
        )
    )


# ── REPLY BUTTON STUBS (MAIN MENU) ───────────────────────────────────────────


@router.message(F.text.startswith("⚖️"))
async def cmd_weight_stub(message: Message):
    """Stub: Weight tracking — not yet implemented."""
    await message.answer(
        "🚧 <b>Трекінг ваги</b>\n\n"
        "Функція запису та графіків ваги на етапі розробки. Слідкуйте за оновленнями!"
    )


@router.callback_query(F.data == "start_set_goal")
async def process_start_set_goal(
    callback: CallbackQuery, state: FSMContext, i18n: I18nContext
):
    """Handle the set-goal inline button during onboarding."""
    if not isinstance(callback.message, Message):
        return await callback.answer()

    await state.set_state(SettingsState.waiting_for_calorie_goal)
    await callback.message.answer(i18n.get("profile-prompt"))

    # Remove the button so the user cannot tap it twice
    await callback.message.delete_reply_markup()
    await callback.answer()


@router.message(F.text.startswith("🍎"))
async def cmd_add_food_btn(message: Message, i18n: I18nContext):
    """Intercept the menu button so it doesn't reach the food parser; show instructions."""
    await message.answer(i18n.get("prompt-add-food"))


@router.callback_query(F.data == "settings_language")
async def process_settings_language_btn(callback: CallbackQuery):
    """Open the language selection menu over the current settings message."""
    if not isinstance(callback.message, Message):
        await callback.answer()
        return

    await callback.message.edit_text(
        text="🌍 Please select your language / Будь ласка, оберіть мову:",
        reply_markup=get_language_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "settings_premium")
async def process_settings_premium_btn(callback: CallbackQuery, i18n: I18nContext):
    """Show the Premium upsell from the settings menu."""
    if not isinstance(callback.message, Message):
        return await callback.answer()

    caption_text = i18n.get("premium-promo")
    btn_text = i18n.get("kb-buy-premium")
    premium_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn_text, url=settings.PREMIUM_URL)]
        ]
    )

    photo_path = "app/assets/images/premium_upsell.jpg"

    try:
        await callback.message.answer_photo(
            photo=FSInputFile(photo_path),
            caption=caption_text,
            reply_markup=premium_kb,
        )
    except Exception as e:
        # File missing or I/O error — fall back to a text message
        import logging

        logging.getLogger(__name__).warning(f"Failed to send premium photo: {e}")
        await callback.message.answer(caption_text, reply_markup=premium_kb)

    await callback.answer()


@router.message(Command("profile"))
async def cmd_profile(message: Message, state: FSMContext, i18n: I18nContext):
    """Start the calorie goal setup flow."""
    await state.set_state(SettingsState.waiting_for_calorie_goal)
    await message.answer(i18n.get("profile-prompt"))


@router.message(SettingsState.waiting_for_calorie_goal)
async def process_calorie_goal(
    message: Message,
    state: FSMContext,
    i18n: I18nContext,
    user: UserDTO,
    user_service: UserService,
):
    if not message.text or not message.from_user:
        return
    if message.text.startswith("/"):
        await state.clear()
        return await message.answer(i18n.get("settings-error"))

    try:
        goal = int(message.text.strip())
        await user_service.update_calorie_goal(user.telegram_id, goal)
        await message.answer(i18n.get("settings-success", goal=goal))
        await state.clear()
    except ValueError:
        return await message.answer(i18n.get("settings-invalid-goal"))
    except DomainError as e:
        if str(e) == "invalid_goal":
            await message.answer(i18n.get("settings-invalid-goal"))
        else:
            await message.answer(i18n.get("settings-error"))
        await state.clear()
    except Exception as e:
        await state.clear()
        raise e


async def _render_dashboard(
    message: Message,
    i18n: I18nContext,
    user: UserDTO,
    analytics_service: AnalyticsService,
    period: str = "day",
    edit_msg: bool = False,
):
    """Shared controller for rendering the dashboard, avoiding code duplication."""
    try:
        stats = await analytics_service.get_statistics(user.telegram_id, period)
    except DomainError:
        text = i18n.get("history-user-not-found")
        return await message.edit_text(text) if edit_msg else await message.answer(text)

    # Show "no meals" text but keep period tabs for navigation
    if not stats.get("has_meals"):
        text = i18n.get("history-no-meals")
        kb = get_dashboard_keyboard(i18n.get, i18n.locale, current_period=period)
        return (
            await message.edit_text(text, reply_markup=kb)
            if edit_msg
            else await message.answer(text, reply_markup=kb)
        )

    ui_progress_bar = TelegramFormatter.generate_progress_bar(stats["percent"])
    title = i18n.get(stats["title_key"], date=stats["date_str"])

    text = i18n.get(
        "history-stats",
        title=title,
        progress=ui_progress_bar,
        percent=stats["percent"],
        total_cal=stats["total_cal"],
        goal=stats["goal"],
        left_cal=stats["left_cal"],
        total_prot=stats["total_prot"],
        total_fat=stats["total_fat"],
        total_carb=stats["total_carb"],
        net_carb=stats["net_carb"],
        fiber=stats["total_fiber"],
        alcohol=stats["total_alcohol"],
    )

    kb = get_dashboard_keyboard(i18n.get, i18n.locale, current_period=period)
    if edit_msg:
        return await message.edit_text(text, reply_markup=kb)
    return await message.answer(text, reply_markup=kb)


@router.message(Command("history"))
@router.message(F.text.startswith("📊"))
async def cmd_history(
    message: Message,
    i18n: I18nContext,
    user: UserDTO,
    analytics_service: AnalyticsService,
):
    """Handle dashboard invocation from the main menu (defaults to 'Day' period)."""
    await _render_dashboard(
        message, i18n, user, analytics_service, period="day", edit_msg=False
    )


@router.callback_query(F.data.startswith("dash_period_"))
async def process_dash_period(
    callback: CallbackQuery,
    i18n: I18nContext,
    user: UserDTO,
    analytics_service: AnalyticsService,
):
    """Handle period tab switching (Day / Week / Month)."""
    if not callback.data or not isinstance(callback.message, Message):
        return await callback.answer()

    period = callback.data.replace("dash_period_", "")
    await _render_dashboard(
        callback.message, i18n, user, analytics_service, period=period, edit_msg=True
    )
    await callback.answer()


@router.callback_query(F.data == "dash_edit_records")
async def process_dash_edit_records(
    callback: CallbackQuery, i18n: I18nContext, user: UserDTO, meal_service: MealService
):
    """Switch the dashboard to the editable daily food log."""
    if not isinstance(callback.message, Message):
        await callback.answer()
        return

    items = await meal_service.get_daily_log(user.telegram_id)
    text = TelegramFormatter.format_daily_log(items, i18n.get, i18n.locale)
    kb = get_daily_log_keyboard(items, i18n.get, i18n.locale)

    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "dash_back_stats")
async def process_dash_back_stats(
    callback: CallbackQuery,
    i18n: I18nContext,
    user: UserDTO,
    analytics_service: AnalyticsService,
):
    """Return from the edit view back to the static day-period stats report."""
    if not isinstance(callback.message, Message):
        return await callback.answer()

    await _render_dashboard(
        callback.message, i18n, user, analytics_service, period="day", edit_msg=True
    )
    await callback.answer()


@router.message(Command("dev_reset"))
async def cmd_dev_reset(message: Message, user: UserDTO, user_service: UserService):
    """Dev backdoor: reset the current user's language to re-test onboarding."""
    await user_service.update_language(user.telegram_id, None)
    await message.answer("✅ Стан скинуто. Тепер ти 'новий' користувач. Тисни /start")
