import logging
from typing import Optional

from pydantic import ValidationError

from app.config import settings
from app.core.constants import NUTRITION_TEXT_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


async def analyze_food_text(
    text: str, user_language: str, vowels: str = "", min_name_length: int = 2
) -> list[FoodItemDTO] | None:
    prompt = NUTRITION_TEXT_PROMPT.format(text=text, user_language=user_language)
    data = await AIService.analyze_text(prompt=prompt)

    if not data or not data.get("items"):
        return None

    valid_items = []
    for item in data["items"]:
        try:
            # 1. Жорстка типізація
            dto = FoodItemDTO(**item, source="openai_text")

            # 2. Антигалюцинатор — вся логіка в NutritionCalculator.sanitize_dto
            #    Скіл не містить математики макронутриєнтів (Domain Leakage усунено)
            sanitized = NutritionCalculator.sanitize_dto(dto, vowels, min_name_length)
            if sanitized is None:
                continue  # фізичні межі порушено — відкидаємо

            valid_items.append(sanitized)

        except ValidationError as e:
            logger.error(
                f"❌ Pydantic Validation Error in LLM item '{item.get('name', 'Unknown')}': {e}"
            )
            continue

    return valid_items if valid_items else None
