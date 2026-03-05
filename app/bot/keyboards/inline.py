from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_weight_keyboard(default_weight: float) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    
    sizes = []
    
    if default_weight and default_weight not in [50.0, 100.0, 200.0, 300.0]:
        builder.button(text=f"⚖️ {default_weight}г (Упаковка)", callback_data=f"weight_{default_weight}")
        sizes.append(1)
    
    builder.button(text="⚖️ 50г", callback_data="weight_50")
    builder.button(text="⚖️ 100г", callback_data="weight_100")
    builder.button(text="⚖️ 200г", callback_data="weight_200")
    builder.button(text="⚖️ 300г", callback_data="weight_300")
    sizes.extend([2, 2])
    
    builder.button(text="✍️ Ввести іншу вагу", callback_data="weight_custom")
    sizes.append(1)
    
    builder.adjust(*sizes)
    
    # Цей return має бути на рівні з builder (без зайвих відступів)
    return builder.as_markup()

def get_edit_meal_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    """Генерує кнопки для зміни ваги кожного продукту в прийомі їжі."""
    builder = InlineKeyboardBuilder()
    
    for item in items:
        builder.button(text=f"✏️ Змінити вагу: {item['name']}", callback_data=f"edit_weight_{item['id']}")
        
    builder.adjust(1)
    
    # Цей return має бути строго поза циклом for
    return builder.as_markup()