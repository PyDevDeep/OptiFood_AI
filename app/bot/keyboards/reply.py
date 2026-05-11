from collections.abc import Callable
from typing import Any

from aiogram.types import ReplyKeyboardMarkup
from aiogram.utils.keyboard import ReplyKeyboardBuilder


def get_main_menu(_get: Callable[..., Any]) -> ReplyKeyboardMarkup:
    """Build the main reply keyboard. Handlers match on emoji prefix, not full text."""
    builder = ReplyKeyboardBuilder()

    builder.button(text=f"🍎 {_get('menu-add-food')}")
    builder.button(text=f"📊 {_get('menu-dashboard')}")
    builder.button(text=f"⚖️ {_get('menu-weight')}")
    builder.button(text=f"🧠 {_get('menu-mentor')}")
    builder.button(text=f"⚙️ {_get('menu-settings')}")

    builder.adjust(1, 2, 2)
    return builder.as_markup(resize_keyboard=True, is_persistent=True)
