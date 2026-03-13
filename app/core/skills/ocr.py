import time
from typing import Any, Dict, List, Optional

from app.core.constants import NUTRITION_VISION_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_service import NutritionService
from app.core.skills.dto_builder import FoodItemMapper


async def analyze_food_image(
    image_bytes: bytes, user_language: str = "uk"
) -> Optional[List[Dict[str, Any]]]:
    """Аналіз фото через єдиний AIService із захистом від галюцинацій."""
    prompt = NUTRITION_VISION_PROMPT.format(user_language=user_language)

    data = await AIService.analyze_image(prompt=prompt, image_bytes=image_bytes)
    if not data or not data.get("items"):
        return None

    valid_items = []
    for i, item in enumerate(data["items"]):
        if not NutritionService.validate_atwater(item):
            continue

        # 2. Зачистка тексту (Броня від переповнення та HTML-крашу)
        clean_item = FoodItemMapper.sanitize_llm_text(item)

        clean_item["source"] = "openai_text"  # або openai_vision
        clean_item["barcode"] = f"txt_{int(time.time())}_{i}"
        valid_items.append(clean_item)

    return valid_items if valid_items else None
