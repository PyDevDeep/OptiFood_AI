import base64
import inspect
import json
import time
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

from app.config import settings


async def analyze_food_image(image_bytes: bytes) -> Optional[List[Dict[str, Any]]]:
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
            Ти — експертний нутриціолог з навичками комп'ютерного зору. Твоє завдання: проаналізувати зображення, розпізнати ВСІ продукти та надати їхню харчову цінність.

            ### ТВОЯ ЛОГІКА РОБОТИ (СТРОГО ПОКРОКОВО):
            1. Ідентифікація (Баланс Агрегації та Декомпозиції): 
            - АГРЕГАЦІЯ (Єдина сутність): Змішані страви (супи, салати, рагу, запіканки), а також комплексні вироби (бургери, сендвічі, шаурма) оцінюй як ОДНУ позицію. Навіть якщо ти чітко бачиш у салаті помідори, огірки, сир та олію — об'єднай їх у єдину страву (наприклад, "Грецький салат" або "Овочевий салат").
            - ДЕКОМПОЗИЦІЯ (Окремі об'єкти): Розділяй страви, які є незалежними гарнірами, основними стравами чи напоями і просто знаходяться поруч на тарілці чи столі (наприклад: "Стейк" окремо, "Пюре" окремо; "Бургер" окремо, "Кола" окремо).
            - Ігноруй нехарчові об'єкти (серветки, прибори, кістки).
            2. Візуальна оцінка ваги та кількості ("amount", "unit", "grams_per_unit"):
            - Використовуй навколишні об'єкти (прибори, посуд) як візуальний масштаб.
            - ЗАЛІЗНЕ ПРАВИЛО: Якщо unit це "г" або "мл", то `grams_per_unit` СУВОРО ЗАВЖДИ має дорівнювати 1.0. Усю візуально оцінену вагу пиши у `amount`. (Наприклад, бачиш ~200г пюре -> amount: 200.0, unit: "г", grams_per_unit: 1.0).
            - Якщо об'єкт штучний (наприклад, 2 шматки хліба), пиши unit: "шт", amount: 2.0, а в `grams_per_unit` — вагу ОДНІЄЇ штуки.
            3. Базові макронутрієнти (БЕЗ МАТЕМАТИКИ): 
            - Харчову цінність (калорії, білки, жири, вуглеводи) вказуй СУВОРО НА 100 ГРАМІВ готового продукту/страви. ЖОДНОЇ МАТЕМАТИКИ З МНОЖЕННЯМ!
            4. Обробка помилок: Якщо на фото взагалі немає їжі — поверни порожній JSON {}.

            ### ПРИКЛАД РОБОТИ (FEW-SHOT):
            Контекст: На тарілці лежить шматок смаженого м'яса (стейк, ~150г), поруч велика порція грецького салату (чітко видно помідори, огірки, сир фета, оливки, ~200г), а поруч стоїть склянка Кока-Коли.
            Вихід:
            {
                "items": [
                    {
                        "name": "Стейк яловичий",
                        "brand": "AI Vision Estimate",
                        "calories_per_100g": 250.0,
                        "protein_per_100g": 26.0,
                        "fat_per_100g": 15.0,
                        "carbs_per_100g": 0.0,
                        "amount": 150.0,
                        "unit": "г",
                        "grams_per_unit": 1.0
                    },
                    {
                        "name": "Грецький салат",
                        "brand": "AI Vision Estimate",
                        "calories_per_100g": 102.0,
                        "protein_per_100g": 3.5,
                        "fat_per_100g": 7.5,
                        "carbs_per_100g": 5.0,
                        "amount": 200.0,
                        "unit": "г",
                        "grams_per_unit": 1.0
                    },
                    {
                        "name": "Кока-Кола",
                        "brand": "AI Vision Estimate",
                        "calories_per_100g": 42.0,
                        "protein_per_100g": 0.0,
                        "fat_per_100g": 0.0,
                        "carbs_per_100g": 10.6,
                        "amount": 250.0,
                        "unit": "мл",
                        "grams_per_unit": 1.0
                    }
                ]
            }

            ### ФОРМАТ ВИВОДУ:
            Поверни ТІЛЬКИ валідний JSON. Жодного тексту до або після. СУВОРО ЗАБОРОНЕНО використовувати Markdown-форматування (ніяких ```json та ```).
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
            # top_p=1.0,      # Залишаємо за замовчуванням, оскільки temp=0.1 вже робить відповідь детермінованою
            response_format={"type": "json_object"},
        )

        result_text = response.choices[0].message.content
        if not result_text:
            return None

        data = json.loads(result_text)
        items = data.get("items", [])
        if not items:
            return None  # Якщо немає розпізнаних продуктів, повертаємо None

        for i, item in enumerate(items):
            item["source"] = "openai_vision"
            item["barcode"] = f"vis_{int(time.time())}_{i}"

        return items

    except Exception as e:
        print(f"Помилка OpenAI Vision: {e}")
        return None
