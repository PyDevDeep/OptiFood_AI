import html
import logging
from typing import Callable

from aiogram.types import InlineKeyboardMarkup

from app.bot.keyboards.inline import get_edit_meal_keyboard

logger = logging.getLogger(__name__)

Translator = Callable[..., str]


class TelegramFormatter:
    @staticmethod
    def format_meal_response(
        result: dict, _get: Translator, locale: str, title_prefix: str = ""
    ) -> str:
        safe_prefix = html.escape(title_prefix) if title_prefix else ""
        header = _get("meal-saved", locale=locale, prefix=safe_prefix)

        response_lines = [header, ""]

        for item in result.get("items", []):
            safe_name = html.escape(str(item.get("name", "Невідомо")))
            item_text = _get(
                "meal-item-row",
                locale=locale,
                name=safe_name,
                weight=item.get("weight"),
                cal=item.get("cal"),
                prot=item.get("prot"),
                fat=item.get("fat"),
                carb=item.get("carb"),
            )
            response_lines.append(item_text)

        footer = _get(
            "total-per-meal",
            locale=locale,
            cals=result.get("total_calories", 0),
            prot=result.get("total_protein", 0),
            fat=result.get("total_fat", 0),
            carb=result.get("total_carbs", 0),
        )
        response_lines.extend(["", footer])

        return "\n".join(response_lines)

    @staticmethod
    def generate_progress_bar(percent: int, length: int = 10) -> str:
        filled_blocks = int((percent / 100) * length)
        return "█" * filled_blocks + "░" * (length - filled_blocks)


class UIBuilder:
    @staticmethod
    def build_success_meal_response(
        result: dict, _get: Translator, locale: str
    ) -> tuple[str, InlineKeyboardMarkup]:
        text = TelegramFormatter.format_meal_response(result, _get, locale)
        items_list = result.get("items", [])
        keyboard = get_edit_meal_keyboard(items_list, _get, locale)

        return text, keyboard
