import time
from typing import Any, Dict, List, Optional

from app.core.constants import NUTRITION_TEXT_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_service import NutritionService
from app.core.skills.dto_builder import FoodItemMapper

async def analyze_food_text(
    text: str, user_language: str = "uk"
) -> Optional[List[Dict[str, Any]]]:
    """Аналіз тексту через єдиний AIService із захистом від галюцинацій."""
    prompt = NUTRITION_TEXT_PROMPT.format(text=text, user_language=user_language)

    data = await AIService.analyze_text(prompt=prompt)
    if not data or not data.get("items"):
        return None

    valid_items = []
    # Фільтруємо кожну розпізнану одиницю їжі
    for i, item in enumerate(data["items"]):
        if not NutritionService.validate_atwater(item):
            continue  # Ігноруємо галюцинацію

        # 2. Зачистка тексту (Броня від переповнення та HTML-крашу)
        clean_item = FoodItemMapper.sanitize_llm_text(item)

        clean_item["source"] = "openai_text"  # або openai_vision
        clean_item["barcode"] = f"txt_{int(time.time())}_{i}"
        valid_items.append(clean_item)

    # Якщо після фільтрації не лишилося нічого валідного - повертаємо None
    return valid_items if valid_items else None
