import base64
import inspect
import json
import time
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

from app.config import settings


async def analyze_food_image(
    image_bytes: bytes, user_language: str
) -> Optional[List[Dict[str, Any]]]:
    """
    Скіл: Використовує OpenAI Vision для розпізнавання їжі на фотографії.
    Повертає структурований JSON з оцінкою продуктів та їх макросів. [cite: 151]
    """
    if not settings.OPENAI_API_KEY:
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())
    base64_image = base64.b64encode(image_bytes).decode("utf-8")

    prompt = inspect.cleandoc(f"""
        You are an expert nutritionist and computer vision specialist. Analyze the image, identify ALL food items, and provide their nutritional value.
        
        CRITICAL RULES:
        1. Aggregation vs. Decomposition: 
           - AGGREGATE: Group mixed dishes (salads, soups, stews) into ONE item with a HIGHLY DESCRIPTIVE name.
           - DECOMPOSE: Strictly separate main dishes, side dishes, sauces, and drinks on the same plate (e.g., Meat, Fries, and Sauce are THREE items).
           - Ignore non-food items (bones, wrappers).
        2. Portions: Estimate the ACTUAL visible amount. If half-eaten, estimate ONLY the remaining portion.
        3. Weight & Units: `unit`="г" or "мл" -> `amount` is total weight, `grams_per_unit`=1.0. If `unit`="шт" -> `amount` is count, `grams_per_unit` is weight of 1 piece.
        4. Macros: Provide macros strictly PER 100g. DO NOT multiply by portion size.
        5. Output Language (CRITICAL): ALL values in the `name` field MUST be translated into the language for locale '{user_language}'.

        EXAMPLE INPUT: A plate with a 150g steak, 200g of Greek salad, and a small bowl of BBQ sauce.
        EXAMPLE OUTPUT (Note: The names below are in English for structural reference, but YOUR names MUST be in '{user_language}'):
        {{
            "items": [
                {{
                    "name": "Beef Steak", 
                    "brand": "AI Vision Estimate",
                    "calories_per_100g": 250.0,
                    "protein_per_100g": 26.0,
                    "fat_per_100g": 15.0,
                    "carbs_per_100g": 0.0,
                    "amount": 150.0,
                    "unit": "г",
                    "grams_per_unit": 1.0
                }},
                {{
                    "name": "Greek Salad with Feta",
                    "brand": "AI Vision Estimate",
                    "calories_per_100g": 102.0,
                    "protein_per_100g": 3.5,
                    "fat_per_100g": 7.5,
                    "carbs_per_100g": 5.0,
                    "amount": 200.0,
                    "unit": "г",
                    "grams_per_unit": 1.0
                }},
                {{
                    "name": "BBQ Sauce",
                    "brand": "AI Vision Estimate",
                    "calories_per_100g": 150.0,
                    "protein_per_100g": 1.0,
                    "fat_per_100g": 0.5,
                    "carbs_per_100g": 35.0,
                    "amount": 30.0,
                    "unit": "г",
                    "grams_per_unit": 1.0
                }}
            ]
        }}
        
        FINAL REMINDER: You MUST translate all "name" fields into '{user_language}'! Return ONLY valid JSON.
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
