import logging
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from app.core.constants import NUTRITION_TEXT_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_service import NutritionService
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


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
            # 1. Жорстка типізація
            dto = FoodItemDTO(**item, source="openai_text")

            # 2. М'яка бізнес-валідація (Етвотер)
            if not NutritionService.validate_atwater(dto):
                logger.warning(
                    f"⚠️ Atwater discrepancy for '{dto.name}'. "
                    f"Stated Kcal: {dto.calories_per_100g}, "
                    f"P: {dto.protein_per_100g}, F: {dto.fat_per_100g}, C: {dto.carbs_per_100g}. "
                    "Forcing recalculation to match macros."
                )
                # РЯТУЄМО ПРОДУКТ: примусово перераховуємо калорії за макросами,
                # замість того, щоб викидати його в смітник.
                dto.calories_per_100g = round(
                    (dto.protein_per_100g * 4)
                    + (dto.fat_per_100g * 9)
                    + (dto.carbs_per_100g * 4),
                    1,
                )

            valid_items.append(dto)

        except ValidationError as e:
            # ТЕПЕР ТИ БАЧИТИМЕШ У ЛОГАХ, ЯКЩО LLM ПОВЕРНЕ КРИВИЙ JSON
            logger.error(
                f"❌ Pydantic Validation Error in LLM item '{item.get('name', 'Unknown')}': {e}"
            )
            continue

    return valid_items if valid_items else None
