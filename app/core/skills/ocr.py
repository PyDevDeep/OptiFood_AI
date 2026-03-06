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
        Analyze the image and return ONLY a JSON object with "items".
        
        CRITICAL RULES:
        1. Identification & Exclusions: Group mixed dishes as ONE item. Separate distinct items. STRICTLY IGNORE non-food items (bones, wrappers).
        2. State & Portions: Estimate the ACTUAL visible amount. If half-eaten, estimate ONLY the remaining portion.
        3. Weight & Units: 
           - Total weight: `unit`="г", `amount`=total weight, `grams_per_unit`=1.0.
           - Discrete items: `unit`="шт", `amount`=count, `grams_per_unit`=weight of ONE piece.
        4. Macros: Provide macros strictly PER 100g. DO NOT multiply by portion size.
        5. No food: If no edible food is present, return {{"items": []}}.
        6. Language (CRITICAL): Translate the `name` field into the language represented by this locale code: '{user_language}'.

        JSON Structure:
        {{
          "items": [
            {{
              "name": "string (translated to '{user_language}')",
              "brand": "AI Vision Estimate",
              "calories_per_100g": float,
              "protein_per_100g": float,
              "fat_per_100g": float,
              "carbs_per_100g": float,
              "amount": float,
              "unit": "г" | "шт" | "мл",
              "grams_per_unit": float
            }}
          ]
        }}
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
