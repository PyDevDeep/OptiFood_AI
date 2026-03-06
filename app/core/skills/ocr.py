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
    Повертає структурований JSON з оцінкою продуктів та їх макросів. [cite: 151]
    """
    if not settings.OPENAI_API_KEY:
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())
    base64_image = base64.b64encode(image_bytes).decode("utf-8")

    # Лаконічний промпт для Vision моделі
    prompt = inspect.cleandoc("""
        Analyze the image and return ONLY a JSON object with "items".
        
        CRITICAL RULES:
        1. Identification & Exclusions: Group mixed dishes (salads, stews, soups) as ONE item. Separate distinct items (e.g., burger and fries = 2 items). STRICTLY IGNORE non-food items (bones, empty wrappers, utensils, napkins).
        2. State & Portions: Estimate the ACTUAL visible amount of food. If a dish is half-eaten, estimate the weight of ONLY the remaining portion shown. Use surrounding objects (forks, plates, hands) for scale.
        3. Weight & Units (IRONCLAD RULE): 
           - If estimating the total weight in grams, set `unit` to "г", put the TOTAL visually estimated weight in `amount`, and `grams_per_unit` MUST be exactly 1.0.
           - If counting discrete items (e.g., 3 eggs, 2 slices of pizza), set `unit` to "шт", `amount` to the count (e.g., 3.0), and `grams_per_unit` to the estimated weight of ONE single piece.
        4. Macros: Provide calories, protein, fat, carbs strictly PER 100g of the food in its current cooked state. DO NOT multiply macros by the portion size.
        5. No food: If no edible food is present, return {"items": []}.

        JSON Structure:
        {
          "items": [
            {
              "name": "string",
              "brand": "AI Vision Estimate",
              "calories_per_100g": float,
              "protein_per_100g": float,
              "fat_per_100g": float,
              "carbs_per_100g": float,
              "amount": float,
              "unit": "г" | "шт" | "мл",
              "grams_per_unit": float
            }
          ]
        }
        """)

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",  # Найбільш вигідна за ціною Vision модель
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}",
                                "detail": "low",  # Економія токенів (65 токенів замість 1000+)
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
        items = data.get("items", [])

        if not items:
            return None

        # Уніфікація метаданих для Orchestrator [cite: 176]
        for i, item in enumerate(items):
            item["source"] = "openai_vision"
            item["barcode"] = f"vis_{int(time.time())}_{i}"

        return items

    except Exception:
        # У продакшн-версії тут потрібен логер
        return None
