import json
import time
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

from app.config import settings
from app.core.constants import NUTRITION_TEXT_PROMPT


async def analyze_food_text(
    text: str, user_language: str = "uk"
) -> Optional[List[Dict[str, Any]]]:
    """
    Скіл: Використовує OpenAI для аналізу тексту про їжу.
    Повертає стандартизований список словників або None. [cite: 120]
    """
    if not settings.OPENAI_API_KEY:
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())

    prompt = NUTRITION_TEXT_PROMPT.format(text=text, user_language=user_language)

    try:
        response = await client.chat.completions.create(
            model=settings.LLM_TEXT_MODEL,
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
