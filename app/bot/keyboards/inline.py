from typing import Callable

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.config import settings


def get_cancel_keyboard(
    _get: Callable, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=_get("kb-cancel", locale=locale), callback_data="cancel_action")
    return builder.as_markup()


Translator = Callable[..., str]


def get_weight_keyboard(
    default_weight: float, _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    sizes = []

    if default_weight and default_weight not in [50.0, 100.0, 200.0, 300.0]:
        btn_text = _get("kb-weight-pack", locale=locale, weight=default_weight)
        builder.button(text=btn_text, callback_data=f"weight_{default_weight}")
        sizes.append(1)

    builder.button(text=_get("kb-weight-50", locale=locale), callback_data="weight_50")
    builder.button(
        text=_get("kb-weight-100", locale=locale), callback_data="weight_100"
    )
    builder.button(
        text=_get("kb-weight-200", locale=locale), callback_data="weight_200"
    )
    builder.button(
        text=_get("kb-weight-300", locale=locale), callback_data="weight_300"
    )
    sizes.extend([2, 2])

    builder.button(
        text=_get("kb-weight-custom", locale=locale), callback_data="weight_custom"
    )
    sizes.append(1)

    builder.adjust(*sizes)
    return builder.as_markup()


def get_edit_meal_keyboard(
    items: list[dict], _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for item in items:
        builder.button(
            text=_get("kb-edit-weight", locale=locale, name=item["name"]),
            callback_data=f"edit_weight_{item['id']}",
        )
        builder.button(
            text=_get("kb-correct-products", locale=locale),
            callback_data=f"correct_product_{item['id']}",
        )

    builder.adjust(2)  # по 2 кнопки в рядку — пара для кожного продукту
    return builder.as_markup()


def get_weight_back_keyboard(
    _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Кнопка 'Назад' для повернення до меню вибору ваги штрих-коду."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=_get("kb-back", locale=locale), callback_data="cancel_barcode_weight"
    )
    return builder.as_markup()


def get_edit_item_weight_keyboard(
    _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text=_get("kb-weight-50", locale=locale), callback_data="ew_val_50")
    builder.button(
        text=_get("kb-weight-100", locale=locale), callback_data="ew_val_100"
    )
    builder.button(
        text=_get("kb-weight-200", locale=locale), callback_data="ew_val_200"
    )
    builder.button(
        text=_get("kb-weight-300", locale=locale), callback_data="ew_val_300"
    )

    builder.button(
        text=_get("kb-weight-custom", locale=locale), callback_data="ew_val_custom"
    )
    builder.button(
        text=_get("kb-delete-item", locale=locale), callback_data="ew_val_delete"
    )
    builder.button(text=_get("kb-cancel", locale=locale), callback_data="ew_cancel")

    builder.adjust(2, 2, 1, 1, 1)
    return builder.as_markup()


def get_edit_weight_back_keyboard(
    _get: Callable, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Клавіатура для повернення до попереднього стану при редагуванні ваги."""
    builder = InlineKeyboardBuilder()
    builder.button(text=_get("kb-back", locale=locale), callback_data="ew_cancel")
    return builder.as_markup()


def get_language_keyboard() -> InlineKeyboardMarkup:
    """Інтерфейс онбордингу для вибору мови."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🇺🇦 Українська", callback_data="set_lang_uk")
    builder.button(text="🇺🇸 English", callback_data="set_lang_en")
    builder.button(text="🇩🇪 Deutsch", callback_data="set_lang_de")
    builder.button(text="🇫🇷 Français", callback_data="set_lang_fr")
    builder.button(text="🇮🇹 Italiano", callback_data="set_lang_it")
    builder.button(text="🇵🇱 Polski", callback_data="set_lang_pl")
    builder.adjust(2)
    return builder.as_markup()


def get_settings_keyboard(_get: Callable) -> InlineKeyboardMarkup:
    """Інлайн меню налаштувань."""
    builder = InlineKeyboardBuilder()
    builder.button(text=f"👤 {_get('kb-profile')}", callback_data="settings_profile")
    builder.button(text=f"🌐 {_get('kb-language')}", callback_data="settings_language")
    builder.button(
        text=f"🔔 {_get('kb-notifications')}", callback_data="settings_notifications"
    )
    builder.button(text=f"💎 {_get('kb-premium')}", callback_data="settings_premium")
    builder.adjust(1)  # Кожна кнопка з нового рядка, як ти просив
    return builder.as_markup()


def get_dashboard_keyboard(
    _get: Callable, locale: str = settings.DEFAULT_LOCALE, current_period: str = "day"
) -> InlineKeyboardMarkup:
    """Інтерфейс дашборду з перемикачами періодів та кнопкою редагування."""
    builder = InlineKeyboardBuilder()

    # Кнопка редагування доступна ТІЛЬКИ для денної статистики
    if current_period == "day":
        builder.button(
            text=_get("kb-edit-records", locale=locale),
            callback_data="dash_edit_records",
        )

    # Формування вкладок з відміткою поточної
    day_text = ("✅ " if current_period == "day" else "") + _get(
        "kb-stat-day", locale=locale
    )
    week_text = ("✅ " if current_period == "week" else "") + _get(
        "kb-stat-week", locale=locale
    )
    month_text = ("✅ " if current_period == "month" else "") + _get(
        "kb-stat-month", locale=locale
    )

    builder.button(text=day_text, callback_data="dash_period_day")
    builder.button(text=week_text, callback_data="dash_period_week")
    builder.button(text=month_text, callback_data="dash_period_month")

    # 1 кнопка в першому ряду (Редагувати), 3 кнопки в другому (Періоди)
    builder.adjust(1, 3) if current_period == "day" else builder.adjust(3)
    return builder.as_markup()


def get_daily_log_keyboard(
    items: list, _get: Callable, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Клавіатура для списку страв за день із кнопками видалення по індексах."""
    builder = InlineKeyboardBuilder()

    for idx, item in enumerate(items, 1):
        builder.button(text=f"🗑 {idx}", callback_data=f"delete_item_{item.id}")

    # Регулюємо вирівнювання: по 4 кнопки видалення в рядок
    builder.adjust(4)

    # Кнопка повернення назад на всю ширину
    builder.row(
        InlineKeyboardButton(
            text=_get("kb-back-to-stats", locale=locale),
            callback_data="dash_back_stats",
        )
    )

    return builder.as_markup()


def get_start_goal_keyboard(
    _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Кнопка для швидкого встановлення цілі під час онбордингу."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=_get("kb-set-goal", locale=locale), callback_data="start_set_goal"
    )
    return builder.as_markup()
