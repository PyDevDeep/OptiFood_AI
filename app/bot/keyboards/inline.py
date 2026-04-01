from typing import Any, Callable

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.config import settings


def get_cancel_keyboard(
    _get: Callable[..., Any], locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Build a single-button cancel keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(text=_get("kb-cancel", locale=locale), callback_data="cancel_action")
    return builder.as_markup()


Translator = Callable[..., str]


def get_weight_keyboard(
    default_weight: float, _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Build a weight selection keyboard with preset buttons and a custom option."""
    builder = InlineKeyboardBuilder()
    sizes: list[int] = []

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
    items: list[dict[str, Any]], _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Build an edit keyboard with edit-weight and correct-product buttons per item."""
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

    builder.adjust(2)  # 2 buttons per row — one pair per product
    return builder.as_markup()


def get_weight_back_keyboard(
    _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Build a Back button to return to the barcode weight selection menu."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=_get("kb-back", locale=locale), callback_data="cancel_barcode_weight"
    )
    return builder.as_markup()


def get_edit_item_weight_keyboard(
    _get: Translator, locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Build the keyboard for editing an existing meal item's weight."""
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
    _get: Callable[..., Any], locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Build a Back button to return to the previous state during weight editing."""
    builder = InlineKeyboardBuilder()
    builder.button(text=_get("kb-back", locale=locale), callback_data="ew_cancel")
    return builder.as_markup()


def get_language_keyboard() -> InlineKeyboardMarkup:
    """Build the onboarding language selection keyboard."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🇺🇦 Українська", callback_data="set_lang_uk")
    builder.button(text="🇺🇸 English", callback_data="set_lang_en")
    builder.button(text="🇩🇪 Deutsch", callback_data="set_lang_de")
    builder.button(text="🇫🇷 Français", callback_data="set_lang_fr")
    builder.button(text="🇮🇹 Italiano", callback_data="set_lang_it")
    builder.button(text="🇵🇱 Polski", callback_data="set_lang_pl")
    builder.adjust(2)
    return builder.as_markup()


def get_settings_keyboard(_get: Translator) -> InlineKeyboardMarkup:
    """Build the settings inline menu."""
    builder = InlineKeyboardBuilder()
    builder.button(text=f"👤 {_get('kb-profile')}", callback_data="settings_profile")
    builder.button(text=f"🌐 {_get('kb-language')}", callback_data="settings_language")
    builder.button(
        text=f"🔔 {_get('kb-notifications')}", callback_data="settings_notifications"
    )
    builder.button(text=f"💎 {_get('kb-premium')}", callback_data="settings_premium")
    builder.adjust(1)  # One button per row
    return builder.as_markup()


def get_dashboard_keyboard(
    _get: Callable[..., Any], locale: str = settings.DEFAULT_LOCALE, current_period: str = "day"
) -> InlineKeyboardMarkup:
    """Build the dashboard keyboard with period tabs and an edit button."""
    builder = InlineKeyboardBuilder()

    # Edit button is available for day period only
    if current_period == "day":
        builder.button(
            text=_get("kb-edit-records", locale=locale),
            callback_data="dash_edit_records",
        )

    # Build period tabs, marking the active one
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

    # 1 button in first row (Edit), 3 buttons in second row (Periods)
    builder.adjust(1, 3) if current_period == "day" else builder.adjust(3)
    return builder.as_markup()


def get_daily_log_keyboard(
    items: list[Any], _get: Callable[..., Any], locale: str = settings.DEFAULT_LOCALE
) -> InlineKeyboardMarkup:
    """Build the daily food log keyboard with numbered delete buttons."""
    builder = InlineKeyboardBuilder()

    for idx, item in enumerate(items, 1):
        builder.button(text=f"🗑 {idx}", callback_data=f"delete_item_{item.id}")

    builder.adjust(4)  # 4 delete buttons per row

    # Full-width back button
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
    """Build a quick set-goal button for the onboarding flow."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text=_get("kb-set-goal", locale=locale), callback_data="start_set_goal"
    )
    return builder.as_markup()
