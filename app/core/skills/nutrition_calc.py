import logging
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from app.core.constants import (
    ATWATER_MULTIPLIERS,
    MAX_CALORIES_PER_100G,
    MAX_MACROS_SUM_PER_100G,
    NUTRITION_TEXT_PROMPT,
)
from app.core.services.ai_service import AIService
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import FoodItemDTO
from app.config import settings

logger = logging.getLogger(__name__)


async def analyze_food_text(
    text: str, user_language: str = settings.DEFAULT_LOCALE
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

            # 2. ФІЗИЧНА РЕАЛЬНІСТЬ (Анти-галюцинатор)
            total_macros = dto.protein_per_100g + dto.fat_per_100g + dto.carbs_per_100g
            if (
                total_macros > MAX_MACROS_SUM_PER_100G
                or dto.calories_per_100g > MAX_CALORIES_PER_100G
            ):
                logger.error(
                    f"❌ LLM Hallucination: Physical limits exceeded for '{dto.name}'. "
                    f"Macros sum: {total_macros}g, Kcal: {dto.calories_per_100g}"
                )
                continue  # Вбиваємо відвертий абсурд

            # 3. М'яка бізнес-валідація (Етвотер)
            if not NutritionCalculator.validate_atwater(dto):
                logger.warning(
                    f"⚠️ Atwater discrepancy for '{dto.name}'. Forcing recalculation."
                )

                # Перерахунок згідно з константами
                dto.calories_per_100g = round(
                    (dto.protein_per_100g * ATWATER_MULTIPLIERS["protein"])
                    + (dto.fat_per_100g * ATWATER_MULTIPLIERS["fat"])
                    + (dto.carbs_per_100g * ATWATER_MULTIPLIERS["carbs"]),
                    1,
                )

            valid_items.append(dto)

        except ValidationError as e:
            logger.error(
                f"❌ Pydantic Validation Error in LLM item '{item.get('name', 'Unknown')}': {e}"
            )
            continue

    return valid_items if valid_items else None
