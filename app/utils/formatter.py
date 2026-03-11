import html
import logging

from aiogram.types import InlineKeyboardMarkup
from aiogram_i18n import I18nContext

from app.bot.keyboards.inline import get_edit_meal_keyboard

logger = logging.getLogger(__name__)


class TelegramFormatter:
    """
    Ізольована логіка формування UI для Telegram.
    Тільки цей клас займається підготовкою даних для ParseMode.HTML.
    """

    @staticmethod
    def format_meal_response(
        result: dict, i18n: I18nContext, title_prefix: str = ""
    ) -> str:
        
        # Екрануємо заголовок, якщо він містить користувацький ввід
        safe_prefix = html.escape(title_prefix) if title_prefix else ""
        header = i18n.get("meal-saved", prefix=safe_prefix)

        response_lines = [header, ""]  # Порожній рядок для відступу перед списком

        for item in result.get("items", []):
            safe_name = html.escape(str(item.get("name", "Невідомо")))

            # Якщо ключа немає, краще отримати KeyError або None, ніж мовчки ставити 0
            item_text = i18n.get(
                "meal-item-row",
                name=safe_name,
                weight=item.get("weight"),
                cal=item.get("cal"),
                prot=item.get("prot"),
                fat=item.get("fat"),
                carb=item.get("carb"),
            )
            response_lines.append(item_text)

        footer = i18n.get("total-per-meal", cals=result.get("total_calories"))
        response_lines.extend(["", footer])  # Порожній рядок для відступу перед футером

        return "\n".join(response_lines)

    @staticmethod
    def generate_progress_bar(percent: int, length: int = 10) -> str:
        """Генерує текстовий прогрес-бар для UI."""
        filled_blocks = int((percent / 100) * length)
        return "█" * filled_blocks + "░" * (length - filled_blocks)


class UIBuilder:
    @staticmethod
    def build_success_meal_response(
        result: dict, i18n: I18nContext
    ) -> tuple[str, InlineKeyboardMarkup]:
        """Інкапсулює логіку створення тексту і кнопок для успішного збереження їжі."""
        # 1. Форматтеру віддаємо ВЕСЬ словник result, як він і просить
        text = TelegramFormatter.format_meal_response(result, i18n)

        # 2. А от для клавіатури дістаємо лише масив items
        items_list = result.get("items", [])
        keyboard = get_edit_meal_keyboard(items_list, i18n.locale)

        return text, keyboard
