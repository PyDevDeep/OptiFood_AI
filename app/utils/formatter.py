import logging

from aiogram_i18n import I18nContext

logger = logging.getLogger(__name__)


class TelegramFormatter:
    """
    Ізольована логіка формування UI для Telegram.
    Тільки цей клас займається локалізацією та HTML-розміткою.
    """

    @staticmethod
    def format_meal_response(
        result: dict, i18n: I18nContext, title_prefix: str = ""
    ) -> str:
        if result.get("status") == "error":
            # Динамічний маппінг із жорстким fallback-ом
            error_msg = result.get("message", "internal")
            error_key = f"error-{error_msg}"

            try:
                return i18n.get(error_key)
            except Exception as e:
                logger.warning(f"Відсутній ключ локалізації '{error_key}': {e}")
                # Fallback на базову помилку, яка ТОЧНО є в messages.ftl
                return i18n.get("error-recognition")

        header = i18n.get("meal-saved", prefix=title_prefix)
        response_text = f"{header}\n\n"

        for item in result.get("items", []):
            item_text = i18n.get(
                "meal-item-row",
                name=item["name"],
                weight=item["weight"],
                cal=item["cal"],
                prot=item["prot"],
                fat=item["fat"],
                carb=item["carb"],
            )
            response_text += f"{item_text}\n"

        footer = i18n.get("total-per-meal", cals=result.get("total_calories", 0))
        response_text += f"\n{footer}"
        return response_text
