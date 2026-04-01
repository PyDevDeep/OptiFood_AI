import html
import logging
from typing import Callable

from aiogram.types import InlineKeyboardMarkup

from app.bot.keyboards.inline import get_edit_meal_keyboard
from app.schemas.food import MealItemResponseDTO, MealResponseDTO

logger = logging.getLogger(__name__)

Translator = Callable[..., str]


class TelegramFormatter:
    """Utility methods for building Telegram HTML-formatted meal messages."""

    @staticmethod
    def _build_meal_text(
        result: MealResponseDTO, 
        _get: Translator, 
        locale: str, 
        single_header_key: str, 
        multi_header_key: str
    ) -> str:
        """Build the meal message text, dispatching to single-item or multi-item layout."""
        is_single = len(result.items) == 1
        
        if is_single:
            item = result.items[0]
            header = _get(single_header_key, locale=locale)
            
            alc = getattr(item, "alcohol", 0.0)
            alc_str = f"\n    🍷 Alcohol: {alc} kcal" if alc > 0 else ""
            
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
                alcohol_str=alc_str
            )
            return f"{header}\n\n{body}"

        header = _get(multi_header_key, locale=locale)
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

        alc_str = f"\n    🍷 Alcohol: {total_alcohol} kcal (empty calories)" if total_alcohol > 0 else ""

        footer = _get(
            "total-per-meal-detailed",
            locale=locale,
            cals=result.total_calories,
            prot=result.total_protein,
            fat=result.total_fat,
            carb=result.total_carbs,
            fiber=total_fiber,
            alcohol_str=alc_str
        )
        response_lines.extend(["-------------------------", footer])

        return "\n".join(response_lines)

    @classmethod
    def format_meal_response(
        cls, result: MealResponseDTO, _get: Translator, locale: str
    ) -> str:
        return cls._build_meal_text(
            result, _get, locale, "meal-saved-single", "meal-saved-multi"
        )

    @classmethod
    def format_updated_meal_response(
        cls, result: MealResponseDTO, _get: Translator, locale: str
    ) -> str:
        return cls._build_meal_text(
            result, _get, locale, "meal-updated-single", "meal-updated-multi"
        )

    @staticmethod
    def generate_progress_bar(percent: int, length: int = 10) -> str:
        filled_blocks = int((percent / 100) * length)
        return "█" * filled_blocks + "░" * (length - filled_blocks)

    @staticmethod
    def format_daily_log(items: list[MealItemResponseDTO], _get: Translator, locale: str) -> str:
        if not items:
            return _get("history-no-meals", locale=locale)
            
        lines = [_get("daily-log-header", locale=locale), ""]
        
        for idx, item in enumerate(items, 1):
            lines.append(f"{idx}. {html.escape(item.name)} ({item.weight}g) — {item.cal} kcal")
            
        return "\n".join(lines)


class UIBuilder:
    """Factory for building (text, keyboard) response pairs for meal messages."""

    @staticmethod
    def build_success_meal_response(
        result: MealResponseDTO, _get: Translator, locale: str
    ) -> tuple[str, InlineKeyboardMarkup]:
        text = TelegramFormatter.format_meal_response(result, _get, locale)
        items_list = [item.model_dump() for item in result.items]
        keyboard = get_edit_meal_keyboard(items_list, _get, locale)

        return text, keyboard

    @staticmethod
    def build_updated_meal_response(
        updated_meal: MealResponseDTO, _get: Translator, locale: str
    ) -> tuple[str, InlineKeyboardMarkup]:
        text = TelegramFormatter.format_updated_meal_response(updated_meal, _get, locale)
        keyboard = get_edit_meal_keyboard(
            [item.model_dump() for item in updated_meal.items],
            _get=_get,
            locale=locale,
        )

        return text, keyboard