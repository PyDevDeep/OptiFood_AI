import html
import logging
from typing import Callable, Tuple, Any

from aiogram.types import InlineKeyboardMarkup

from app.bot.keyboards.inline import get_edit_meal_keyboard
from app.schemas.food import MealResponseDTO

logger = logging.getLogger(__name__)

Translator = Callable[..., str]


class TelegramFormatter:
    @staticmethod
    def format_meal_response(
        result: MealResponseDTO, _get: Translator, locale: str
    ) -> str:
        is_single = len(result.items) == 1
        
        if is_single:
            item = result.items[0]
            header = _get("meal-saved-single", locale=locale)
            body = _get(
                "meal-item-detailed",
                locale=locale,
                name=html.escape(item.name),
                weight=item.weight,
                cal=item.cal,
                prot=item.prot,
                fat=item.fat,
                carb=item.carb,
                fiber=getattr(item, "fiber", 0.0),
                alcohol=getattr(item, "alcohol", 0.0)
            )
            return f"{header}\n\n{body}"

        # Логіка для 2+ продуктів
        header = _get("meal-saved-multi", locale=locale)
        response_lines = [header, ""]
        
        total_fiber = 0.0
        total_alcohol = 0.0

        for item in result.items:
            response_lines.append(
                _get(
                    "meal-item-row-short",
                    locale=locale,
                    name=html.escape(item.name),
                    weight=item.weight,
                    cal=item.cal
                )
            )
            total_fiber += getattr(item, "fiber", 0.0)
            total_alcohol += getattr(item, "alcohol", 0.0)

        footer = _get(
            "total-per-meal-detailed",
            locale=locale,
            cals=result.total_calories,
            prot=result.total_protein,
            fat=result.total_fat,
            carb=result.total_carbs,
            fiber=total_fiber,
            alcohol=total_alcohol
        )
        response_lines.extend(["-------------------------", footer])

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

    @staticmethod
    def build_updated_meal_response(
        updated_meal: MealResponseDTO, _get: Callable, locale: str
    ) -> Tuple[str, InlineKeyboardMarkup]:
        lines = [_get("meal-updated"), ""]

        for item in updated_meal.items:
            lines.append(
                _get(
                    "meal-item-row",
                    name=item.name,
                    weight=item.weight,
                    cal=item.cal,
                    prot=item.prot,
                    fat=item.fat,
                    carb=item.carb,
                )
            )

        lines.extend(
            [
                "",
                _get(
                    "total-per-meal",
                    cals=updated_meal.total_calories,
                    prot=updated_meal.total_protein,
                    fat=updated_meal.total_fat,
                    carb=updated_meal.total_carbs,
                ),
            ]
        )

        keyboard = get_edit_meal_keyboard(
            [item.model_dump() for item in updated_meal.items],
            _get=_get,
            locale=locale,
        )

        return "\n".join(lines), keyboard
