import inspect
import json
import time
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

from app.config import settings


async def analyze_food_text(text: str) -> Optional[List[Dict[str, Any]]]:
    """
    Скіл: Використовує OpenAI для аналізу тексту про їжу.
    Повертає стандартизований список словників або None. [cite: 120]
    """
    if not settings.OPENAI_API_KEY:
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())

    # Оптимізований системний промпт для економії токенів та точності [cite: 13, 121]
    prompt = inspect.cleandoc(f"""
        Analyze food text and return ONLY a JSON object with "items".
        
        CRITICAL RULES:
        1. Context & Exclusions: If the user says they DID NOT eat something, DO NOT include it.
        2. Fractions & Math: Calculate actual eaten weight for `amount`.
        3. Estimations & Volumes: Realistically estimate missing weights. Note that "0.5" or "0.33" of a drink means 500 ml or 330 ml respectively.
        4. Metrics: If unit is "г" or "мл", grams_per_unit MUST be 1.0.
        5. Macros: Provide macros strictly PER 100g. DO NOT multiply by portion weight.
        6. Inclusions (Drinks): ALWAYS include drinks (cola, juice, alcohol, coffee, tea). Only ignore literal medicine/pills. 
        7. Language (CRITICAL): The `name` field MUST be in the EXACT SAME language as the input text (e.g., if input is Spanish, output Spanish; if Ukrainian, output Ukrainian).

        Structure:
        {{
          "items": [
            {{
              "name": "string (in the same language as the input)",
              "brand": "AI Estimate",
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

        Input: "{text}"
        """)

    try:
        response = await client.chat.completions.create(
            model="gpt-4o-mini",  # Дешевша модель для структурованого парсингу [cite: 11]
            messages=[{"role": "system", "content": prompt}],
            temperature=0.1,
            response_format={"type": "json_object"},  # Гарантує валідний JSON
        )

        result_text = response.choices[0].message.content
        if not result_text:
            return None

        data = json.loads(result_text)
        items = data.get("items", [])

        if not items:
            return None

        # Додаємо метадані для ідентифікації джерела в Orchestrator [cite: 149-150]
        for i, item in enumerate(items):
            item["source"] = "openai_text"
            item["barcode"] = f"txt_{int(time.time())}_{i}"

        return items

    except Exception:
        # В реальному проєкті тут має бути logger.error
        return None
