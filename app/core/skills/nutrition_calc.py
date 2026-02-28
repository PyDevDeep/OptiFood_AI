import inspect  # ДОДАНО
import json
import time
from typing import Any, Dict, Optional

from openai import AsyncOpenAI

from app.config import settings


async def analyze_food_text(text: str) -> Optional[Dict[str, Any]]:
    """
    Скіл: Використовує OpenAI для аналізу тексту про їжу.
    Повертає стандартизований словник з БЖВ або None, якщо це не їжа.
    """
    if not settings.OPENAI_API_KEY:
        print("Відсутній OPENAI_API_KEY")
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())

    prompt = inspect.cleandoc(f"""
        Ти — нутриціолог-аналітик. Твоє завдання: проаналізувати весь текст і видати результат НА 100 ГРАМІВ.

        ### ОБ'ЄКТ АНАЛІЗУ: "{text}"

        ### ТВОЯ ЛОГІКА РОБОТИ (СТРОГО):
        1. Знайди ВСІ продукти та напої у тексті. Не ігноруй жодного компонента!
        2. Визнач вагу КОЖНОГО елемента окремо (наприклад: бургер ~250г, кола = 300г).
        3. Знайди ЗАГАЛЬНУ вагу (суму) всіх компонентів і запиши її в "default_weight" (наприклад: 550.0).
        4. У поле "name" запиши всі продукти через плюс (наприклад: "Бургер з яловичиною + Кола").
        5. Вирахуй загальну кількість калорій та БЖВ для всієї маси, а потім розділи так, щоб отримати середнє значення рівно НА 100 ГРАМІВ цього "комбо".
        6. Якщо текст взагалі не містить їжі — поверни порожній JSON {{}}.

        ### ФОРМАТ JSON (БЕЗ MARKDOWN ТА ПОЯСНЕНЬ):
        {{
            "name": "Усі складові через +",
            "brand": "AI Estimate",
            "calories_per_100g": float,
            "protein_per_100g": float,
            "fat_per_100g": float,
            "carbs_per_100g": float,
            "default_weight": float
        }}
    """)

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        result_text = response.choices[0].message.content
        if not result_text:
            return None

        data = json.loads(result_text)

        if "name" not in data:
            return None

        data["source"] = "openai_text"
        data["barcode"] = f"txt_{int(time.time())}"

        return data

    except Exception as e:
        print(f"Помилка OpenAI: {e}")
        return None
