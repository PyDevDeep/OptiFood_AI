import html
import logging
from typing import Callable

from aiogram.types import InlineKeyboardMarkup

from app.bot.keyboards.inline import get_edit_meal_keyboard
from app.schemas.food import MealResponseDTO

logger = logging.getLogger(__name__)

Translator = Callable[..., str]


class TelegramFormatter:
    @staticmethod
    def format_meal_response(
        result: MealResponseDTO, _get: Translator, locale: str, title_prefix: str = ""
    ) -> str:
        safe_prefix = html.escape(title_prefix) if title_prefix else ""
        header = _get("meal-saved", locale=locale, prefix=safe_prefix)

        response_lines = [header, ""]

        for item in result.items:
            safe_name = html.escape(str(item.name))
            item_text = _get(
                "meal-item-row",
                locale=locale,
                name=safe_name,
                weight=item.weight,
                cal=item.cal,
                prot=item.prot,
                fat=item.fat,
                carb=item.carb,
            )
            response_lines.append(item_text)

        footer = _get(
            "total-per-meal",
            locale=locale,
            cals=result.total_calories,
            prot=result.total_protein,
            fat=result.total_fat,
            carb=result.total_carbs,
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
        result: MealResponseDTO, _get: Translator, locale: str
    ) -> tuple[str, InlineKeyboardMarkup]:
        text = TelegramFormatter.format_meal_response(result, _get, locale)
        # Оскільки клавіатура теж очікує список словників (в ідеалі її теж треба перевести на DTO),
        # ми можемо передати їй словники, або змінити саму клавіатуру.
        # Для сумісності з `get_edit_meal_keyboard` поки зробимо model_dump:
        items_list = [item.model_dump() for item in result.items]
        keyboard = get_edit_meal_keyboard(items_list, _get, locale)

        return text, keyboard
