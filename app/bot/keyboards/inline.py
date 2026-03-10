from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.config import settings


def get_weight_keyboard(
    default_weight: float, locale: str = "uk"
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    sizes = []

    if default_weight and default_weight not in [50.0, 100.0, 200.0, 300.0]:
        btn_text = settings.i18n_core.get(
            "kb-weight-pack", locale=locale, weight=default_weight
        )
        builder.button(text=btn_text, callback_data=f"weight_{default_weight}")
        sizes.append(1)

    builder.button(
        text=settings.i18n_core.get("kb-weight-50", locale=locale),
        callback_data="weight_50",
    )
    builder.button(
        text=settings.i18n_core.get("kb-weight-100", locale=locale),
        callback_data="weight_100",
    )
    builder.button(
        text=settings.i18n_core.get("kb-weight-200", locale=locale),
        callback_data="weight_200",
    )
    builder.button(
        text=settings.i18n_core.get("kb-weight-300", locale=locale),
        callback_data="weight_300",
    )
    sizes.extend([2, 2])

    builder.button(
        text=settings.i18n_core.get("kb-weight-custom", locale=locale),
        callback_data="weight_custom",
    )
    sizes.append(1)

    builder.adjust(*sizes)
    return builder.as_markup()


def get_edit_meal_keyboard(
    items: list[dict], locale: str = "uk"
) -> InlineKeyboardMarkup:
    """Генерує кнопки для зміни ваги кожного продукту в прийомі їжі."""
    builder = InlineKeyboardBuilder()

    for item in items:
        btn_text = settings.i18n_core.get(
            "kb-edit-weight", locale=locale, name=item["name"]
        )
        builder.button(text=btn_text, callback_data=f"edit_weight_{item['id']}")

    builder.adjust(1)
    return builder.as_markup()


def get_edit_item_weight_keyboard(locale: str = "uk") -> InlineKeyboardMarkup:
    """Генерує клавіатуру для швидкої зміни ваги існуючого запису."""
    builder = InlineKeyboardBuilder()

    # Кнопки зі стандартною вагою
    builder.button(
        text=settings.i18n_core.get("kb-weight-50", locale=locale),
        callback_data="ew_val_50",
    )
    builder.button(
        text=settings.i18n_core.get("kb-weight-100", locale=locale),
        callback_data="ew_val_100",
    )
    builder.button(
        text=settings.i18n_core.get("kb-weight-200", locale=locale),
        callback_data="ew_val_200",
    )
    builder.button(
        text=settings.i18n_core.get("kb-weight-300", locale=locale),
        callback_data="ew_val_300",
    )

    # Кнопка для ручного вводу (перехід до вводу текстом)
    builder.button(
        text=settings.i18n_core.get("kb-weight-custom", locale=locale),
        callback_data="ew_val_custom",
    )

    # Кнопка скасування
    builder.button(
        text=settings.i18n_core.get("kb-cancel", locale=locale),
        callback_data="ew_cancel",
    )

    # Компонуємо: 2 кнопки в рядку, потім ще 2, потім 1, і ще 1 велика
    builder.adjust(2, 2, 1, 1)

    return builder.as_markup()
