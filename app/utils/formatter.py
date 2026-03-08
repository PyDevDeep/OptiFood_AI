from aiogram_i18n import I18nContext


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
            # Маппінг помилок на ключі i18n
            error_key = f"error-{result.get('message', 'internal')}"
            return i18n.get(error_key)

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
