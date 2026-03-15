import time
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from app.core.constants import NUTRITION_TEXT_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_service import NutritionService
from app.core.skills.dto_builder import FoodItemMapper
from app.schemas.food import FoodItemDTO


async def analyze_food_text(
    text: str, user_language: str = "uk"
) -> list[FoodItemDTO] | None:
    prompt = NUTRITION_TEXT_PROMPT.format(text=text, user_language=user_language)
    data = await AIService.analyze_text(prompt=prompt)

    if not data or not data.get("items"):
        return None

    valid_items = []
    for i, item in enumerate(data["items"]):
        try:
            # 1. Жорстка типізація та санітизація через Pydantic
            dto = FoodItemDTO(
                **item, source="openai_text", barcode=f"txt_{int(time.time())}_{i}"
            )

            # 2. Бізнес-валідація (Етвотер) працює вже зі строго типізованим DTO
            if not NutritionService.validate_atwater(dto):
                continue

            valid_items.append(dto)

        except ValidationError:
            # Ігноруємо галюцинації LLM (наприклад, коли прийшов string замість float)
            continue

    return valid_items if valid_items else None
