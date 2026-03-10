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
        if result.get("status") == "error":
            error_msg = result.get("message", "internal")
            error_key = f"error-{error_msg}"

            try:
                return i18n.get(error_key)
            except Exception as e:
                logger.warning(f"Відсутній ключ локалізації '{error_key}': {e}")
                return i18n.get("error-recognition")

        # Екрануємо заголовок, якщо він містить користувацький ввід
        safe_prefix = html.escape(title_prefix) if title_prefix else ""
        header = i18n.get("meal-saved", prefix=safe_prefix)

        response_lines = [f"{header}\n"]

        for item in result.get("items", []):
            # Броня від HTML-ін'єкцій на рівні UI
            safe_name = html.escape(str(item.get("name", "Невідомо")))

            item_text = i18n.get(
                "meal-item-row",
                name=safe_name,
                weight=item.get("weight", 0),
                cal=item.get("cal", 0),
                prot=item.get("prot", 0),
                fat=item.get("fat", 0),
                carb=item.get("carb", 0),
            )
            response_lines.append(item_text)

        footer = i18n.get("total-per-meal", cals=result.get("total_calories", 0))
        response_lines.append(f"\n{footer}")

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
