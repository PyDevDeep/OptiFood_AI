from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def get_weight_keyboard(default_weight: float) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    sizes = []

    # Якщо API віддало нестандартну вагу, показуємо її першою (на всю ширину)
    if default_weight and default_weight not in [50.0, 100.0, 200.0, 300.0]:
        builder.button(
            text=f"⚖️ {default_weight}г (Упаковка)",
            callback_data=f"weight_{default_weight}",
        )
        sizes.append(1)

    # Стандартні кнопки
    builder.button(text="⚖️ 50г", callback_data="weight_50")
    builder.button(text="⚖️ 100г", callback_data="weight_100")
    builder.button(text="⚖️ 200г", callback_data="weight_200")
    builder.button(text="⚖️ 300г", callback_data="weight_300")
    sizes.extend([2, 2])  # По 2 кнопки в рядку для цих 4 кнопок

    # Кнопка для ручного введення
    builder.button(text="✍️ Ввести іншу вагу", callback_data="weight_custom")
    sizes.append(1)  # Ця кнопка на всю ширину

    # Застосовуємо форматування рядків
    builder.adjust(*sizes)

    return builder.as_markup()
