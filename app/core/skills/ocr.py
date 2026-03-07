import base64
import json
import time
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

from app.config import settings
from app.core.constants import NUTRITION_VISION_PROMPT


async def analyze_food_image(
    image_bytes: bytes, user_language: str = "uk"
) -> Optional[List[Dict[str, Any]]]:
    """
    Скіл: Використовує OpenAI Vision для розпізнавання їжі на фотографії.
    Повертає структурований JSON з оцінкою продуктів та їх макросів. [cite: 151]
    """
    if not settings.OPENAI_API_KEY:
        return None

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())
    base64_image = base64.b64encode(image_bytes).decode("utf-8")

    prompt = NUTRITION_VISION_PROMPT.format(user_language=user_language)

    try:
        response = await client.chat.completions.create(
            model=settings.LLM_VISION_MODEL,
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
