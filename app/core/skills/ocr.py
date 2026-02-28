import base64
import inspect
import json
import time
from typing import Any, Dict, Optional

from openai import AsyncOpenAI

from app.config import settings


async def analyze_food_image(image_bytes: bytes) -> Optional[Dict[str, Any]]:
    """
    Скіл: Використовує OpenAI Vision для розпізнавання їжі на фотографії.
    """
    if not settings.OPENAI_API_KEY:
        print("Відсутній OPENAI_API_KEY")
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())

    # Конвертуємо байти зображення у Base64 для відправки в OpenAI
    base64_image = base64.b64encode(image_bytes).decode("utf-8")

    prompt = inspect.cleandoc("""
        Ти — експертний нутриціолог з навичками комп'ютерного зору.
        
        ### ЗАВДАННЯ:
        1. Ідентифікуй всі їстівні об'єкти на зображенні.
        2. Якщо об'єктів декілька (наприклад, стейк і овочі), проаналізуй їх як одну цілісну страву.
        3. Розрахуй середню харчову цінність СУВОРО НА 100 ГРАМІВ готового продукту.
        4. Оціни стандартну вагу порції (default_weight) у грамах. Для максимально точної оцінки використовуй навколишні об'єкти (столові прибори, посуд, телефон тощо) як візуальний масштаб.
        5. Якщо на фото немає їжі — поверни порожній об'єкт {}.

        ### ФОРМАТ JSON (БЕЗ MARKDOWN ТА ТЕКСТУ):
        {
            "name": "Назва страви українською мовою",
            "brand": "AI Vision Estimate",
            "calories_per_100g": float,
            "protein_per_100g": float,
            "fat_per_100g": float,
            "carbs_per_100g": float,
            "default_weight": float
        }
    """)

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}",
                                "detail": "auto",  # Модель сама обере роздільну здатність для економії токенів
                            },
                        },
                    ],
                }
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        result_text = response.choices[0].message.content
        if not result_text:
            return None

        data = json.loads(result_text)

        if "name" not in data:
            return None

        data["source"] = "openai_vision"
        # Генеруємо фейковий штрих-код для нашої бази
        data["barcode"] = f"vis_{int(time.time())}"

        return data

    except Exception as e:
        print(f"Помилка OpenAI Vision: {e}")
        return None
