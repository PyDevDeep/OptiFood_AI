import time
from typing import Any, Dict, List, Optional

from app.core.constants import NUTRITION_VISION_PROMPT
from app.core.services.ai_service import AIService


async def analyze_food_image(
    image_bytes: bytes, user_language: str = "uk"
) -> Optional[List[Dict[str, Any]]]:
    """Аналіз фото через єдиний AIService."""
    prompt = NUTRITION_VISION_PROMPT.format(user_language=user_language)

    data = await AIService.analyze_image(prompt=prompt, image_bytes=image_bytes)
    if not data or not data.get("items"):
        return None

    items = data["items"]
    # Зберігаємо генерацію унікальних ID
    for i, item in enumerate(items):
        item["source"] = "openai_vision"
        item["barcode"] = f"vis_{int(time.time())}_{i}"

    return items
