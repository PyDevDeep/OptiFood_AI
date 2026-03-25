from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram_i18n import I18nContext

from app.bot.keyboards.inline import get_language_keyboard
from app.bot.states.settings import SettingsState
from app.core.exceptions import DomainError
from app.core.services.analytics_service import AnalyticsService
from app.core.services.user_service import UserService
from app.schemas.user import UserDTO
from app.utils.formatter import TelegramFormatter
from app.bot.keyboards.reply import get_main_menu
from app.bot.keyboards.inline import get_language_keyboard, get_settings_keyboard
import os
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from app.config import settings
from app.bot.keyboards.inline import get_dashboard_keyboard, get_daily_log_keyboard
from app.core.services.nutrition_service import MealService

PREMIUM_UPSELL_PHOTO_PATH = os.path.join("app", "assets", "images", "premium_upsell.jpg")
PHOTO_EXISTS = os.path.exists(PREMIUM_UPSELL_PHOTO_PATH)
router = Router()


@router.message(CommandStart())
async def cmd_start(
    message: Message, state: FSMContext, i18n: I18nContext, user: UserDTO
):
    """Обробка команди /start. Юзер вже гарантовано створений у Middleware."""
    await state.clear()
    
    # Використовуємо наш DTO для перевірки статусу онбордингу
    if not user.language_code:
        await message.answer(
            text="🌍 Please select your language / Будь ласка, оберіть мову:",
            reply_markup=get_language_keyboard()
        )
        return
        
    await message.answer(
        text=i18n.get("start-welcome"),
        reply_markup=get_main_menu(i18n.get)
    )


@router.callback_query(F.data.startswith("set_lang_"))
async def process_language_selection(
    callback: CallbackQuery,
    i18n: I18nContext,
    user: UserDTO,
    user_service: UserService,
):
    """Обробляє вибір мови та видає головне меню."""
    if not callback.data or not isinstance(callback.message, Message):
        await callback.answer()
        return

    lang_code = callback.data.replace("set_lang_", "")
    await user_service.update_language(user.telegram_id, lang_code)
    await i18n.set_locale(lang_code)
    
    # Видаляємо інлайн-клавіатуру вибору мови
    await callback.message.delete()
    
    # Надсилаємо нове повідомлення з Reply Keyboard
    await callback.message.answer(
        text=i18n.get("start-welcome"),
        reply_markup=get_main_menu(i18n.get)
    )
    await callback.answer()


@router.message(F.text.startswith("⚙️"))
async def cmd_settings(message: Message, i18n: I18nContext):
    """Обробник кнопки Налаштування з головного меню."""
    await message.answer(
        text=i18n.get("settings-menu-text"),
        reply_markup=get_settings_keyboard(i18n.get)
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, i18n: I18nContext):
    """Глобальне скасування будь-якого активного стану FSM."""
    current_state = await state.get_state()
    if current_state is None:
        await message.answer(i18n.get("cancel-no-active"))
        return
    await state.clear()
    await message.answer(i18n.get("cancel-success"), reply_markup=None)
# ── ЗАГЛУШКИ ДЛЯ ІНЛАЙН-КНОПОК (НАЛАШТУВАННЯ) ───────────────────────────────

@router.callback_query(F.data == "settings_profile")
async def process_settings_profile_stub(callback: CallbackQuery):
    """Заглушка: Мій профіль."""
    await callback.answer(
        "🚧 Розділ 'Мій профіль' знаходиться в розробці. Незабаром тут можна буде змінити цілі.",
        show_alert=True
    )

@router.callback_query(F.data == "settings_notifications")
async def process_settings_notifications_stub(callback: CallbackQuery):
    """Заглушка: Сповіщення."""
    await callback.answer(
        "🚧 Розділ 'Сповіщення' в розробці. Ви зможете налаштувати нагадування про прийоми їжі.",
        show_alert=True
    )


# ── ЗАГЛУШКИ ДЛЯ РЕПЛАЙ-КНОПОК (ГОЛОВНЕ МЕНЮ) ───────────────────────────────

@router.message(F.text.startswith("🧠"))
async def cmd_mentor_stub(message: Message):
    """Заглушка: Ментор / Поради."""
    await message.answer(
        "🚧 <b>Ментор / Поради</b>\n\n"
        "Ця функція скоро з'явиться! AI аналізуватиме твій раціон і даватиме персональні рекомендації."
    )

@router.message(F.text.startswith("⚖️"))
async def cmd_weight_stub(message: Message):
    """Заглушка: Вага."""
    await message.answer(
        "🚧 <b>Трекінг ваги</b>\n\n"
        "Функція запису та графіків ваги на етапі розробки. Слідкуйте за оновленнями!"
    )

@router.message(F.text.startswith("🍎"))
async def cmd_add_food_btn(message: Message, i18n: I18nContext):
    """
    Перехоплює кнопку меню, щоб вона не потрапила в парсер продуктів.
    Видає інструкцію, що саме бот очікує від юзера.
    """
    # Текст 'prompt-add-food' має бути у твоєму .ftl файлі 
    # (напр: "Надішли мені фото страви, голосове повідомлення або просто напиши текстом, що ти з'їв.")
    await message.answer(i18n.get("prompt-add-food"))

@router.callback_query(F.data == "settings_language")
async def process_settings_language_btn(callback: CallbackQuery):
    """Відкриває меню вибору мови поверх поточного повідомлення налаштувань."""
    if not isinstance(callback.message, Message):
        await callback.answer()
        return

    await callback.message.edit_text(
        text="🌍 Please select your language / Будь ласка, оберіть мову:",
        reply_markup=get_language_keyboard()
    )
    await callback.answer()
@router.callback_query(F.data == "settings_premium")
async def process_settings_premium_btn(callback: CallbackQuery, i18n: I18nContext):
    """Показує рекламу Premium з меню налаштувань. Не перериває ліміти користувача."""
    if not isinstance(callback.message, Message):
        await callback.answer()
        return

    # Беремо текст промоції (додай цей ключ у messages.ftl, щоб не писало "Ліміт вичерпано")
    caption_text = i18n.get("premium-promo") 
    btn_text = i18n.get("kb-buy-premium")

    premium_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn_text, url=settings.PREMIUM_URL)]
        ]
    )

    if PHOTO_EXISTS:
        await callback.message.answer_photo(
            photo=FSInputFile(PREMIUM_UPSELL_PHOTO_PATH),
            caption=caption_text,
            reply_markup=premium_kb,
        )
    else:
        await callback.message.answer(caption_text, reply_markup=premium_kb)
        
    await callback.answer() # Прибирає значок завантаження з кнопки        
@router.message(Command("profile"))
async def cmd_profile(message: Message, state: FSMContext, i18n: I18nContext):
    """Запускає процес налаштування цілей користувача."""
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


@router.message(Command("history"))
@router.message(F.text.startswith("📊"))
async def cmd_history(
    message: Message,
    i18n: I18nContext,
    user: UserDTO,
    analytics_service: AnalyticsService,
):
    """Виводить статистику за день, використовуючи AnalyticsService."""
    try:
        stats = await analytics_service.get_daily_statistics(user.telegram_id)
    except DomainError:
        return await message.answer(i18n.get("history-user-not-found"))

    if not stats.get("has_meals"):
        return await message.answer(i18n.get("history-no-meals"))

    ui_progress_bar = TelegramFormatter.generate_progress_bar(stats["percent"])

    await message.answer(
        i18n.get(
            "history-stats",
            date=stats["date_str"],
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
        ),
        reply_markup=get_dashboard_keyboard(i18n.get, i18n.locale)
    )

@router.callback_query(F.data == "dash_edit_records")
async def process_dash_edit_records(
    callback: CallbackQuery, 
    i18n: I18nContext, 
    user: UserDTO, 
    meal_service: MealService
):
    """Змінює звіт на список страв за поточний день."""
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
    analytics_service: AnalyticsService
):
    """Повертає вікно редагування страв назад у режим статичного звіту."""
    if not isinstance(callback.message, Message):
        await callback.answer()
        return

    stats = await analytics_service.get_daily_statistics(user.telegram_id)
    ui_progress_bar = TelegramFormatter.generate_progress_bar(stats["percent"])
    
    text = i18n.get(
        "history-stats",
        date=stats["date_str"],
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
    await callback.message.edit_text(
        text, 
        reply_markup=get_dashboard_keyboard(i18n.get, i18n.locale)
    )
    await callback.answer()
@router.message(Command("dev_reset"))
async def cmd_dev_reset(message: Message, user: UserDTO, user_service: UserService):
    """Бекдор для тестування онбордингу. Скидає мову поточного юзера."""
    await user_service.update_language(user.telegram_id, None)
    await message.answer("✅ Стан скинуто. Тепер ти 'новий' користувач. Тисни /start")