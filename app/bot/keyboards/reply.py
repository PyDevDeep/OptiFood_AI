from typing import Callable
from aiogram.types import ReplyKeyboardMarkup
from aiogram.utils.keyboard import ReplyKeyboardBuilder

def get_main_menu(_get: Callable) -> ReplyKeyboardMarkup:
    """
    Головне меню. Значення тексту береться з перекладів (ftl).
    ВАЖЛИВО: Хендлери повинні реагувати на префікс-емодзі, а не на весь текст.
    """
    builder = ReplyKeyboardBuilder()
    
    # Рядок 1 (Широка)
    builder.button(text=f"🍎 {_get('menu-add-food')}")
    # Рядок 2
    builder.button(text=f"📊 {_get('menu-dashboard')}")
    builder.button(text=f"⚖️ {_get('menu-weight')}")
    # Рядок 3
    builder.button(text=f"🧠 {_get('menu-mentor')}")
    builder.button(text=f"⚙️ {_get('menu-settings')}")
    
    builder.adjust(1, 2, 2)
    return builder.as_markup(resize_keyboard=True, is_persistent=True)