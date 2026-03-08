import time
from typing import Any, Dict, List, Optional

from app.core.constants import NUTRITION_TEXT_PROMPT
from app.core.services.ai_service import AIService


async def analyze_food_text(
    text: str, user_language: str = "uk"
) -> Optional[List[Dict[str, Any]]]:
    """Аналіз тексту через єдиний AIService."""
    prompt = NUTRITION_TEXT_PROMPT.format(text=text, user_language=user_language)

    data = await AIService.analyze_text(prompt=prompt)
    if not data or not data.get("items"):
        return None

    items = data["items"]
    # Зберігаємо генерацію унікальних ID для репозиторію
    for i, item in enumerate(items):
        item["source"] = "openai_text"
        item["barcode"] = f"txt_{int(time.time())}_{i}"

    return items
