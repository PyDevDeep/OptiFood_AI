from aiogram_i18n import I18nContext

class TelegramFormatter:
    """
    Ізольована логіка формування UI для Telegram.
    Тільки цей клас знає про HTML та специфіку відображення.
    """
    
    @staticmethod
    def format_meal_response(result: dict, i18n: I18nContext) -> str:
        if result.get("status") == "error":
            return i18n.get(f"error-{result.get('message', 'internal')}")

        total_cal = result.get("total_calories", 0)
        items = result.get("items", [])
        
        text = i18n.get("meal-saved", cal=total_cal) + "\n\n"
        
        for item in items:
            name = item.get("name", "Unknown")
            weight = item.get("weight", 0)
            cal = item.get("cal", 0)
            text += f"▪️ {name} ({weight}g) — {cal} kcal\n"
            
        return text