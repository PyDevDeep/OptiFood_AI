import logging

from pydantic import ValidationError

from app.core.constants import NUTRITION_TEXT_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


async def analyze_food_text(
    text: str, user_language: str, vowels: str = "", min_name_length: int = 2
) -> list[FoodItemDTO] | None:
    """Send text to the LLM, validate each item, and return sanitized FoodItemDTOs."""
    prompt = NUTRITION_TEXT_PROMPT.format(text=text, user_language=user_language)
    data = await AIService.analyze_text(prompt=prompt)

    if not data or not data.get("items"):
        return None

    valid_items: list[FoodItemDTO] = []
    for item in data["items"]:
        try:
            dto = FoodItemDTO(**item, source="openai_text")
            sanitized = NutritionCalculator.sanitize_dto(dto, vowels, min_name_length)
            if sanitized is None:
                continue  # physical limits violated — discard

            valid_items.append(sanitized)

        except ValidationError as e:
            logger.error(
                f"Pydantic validation error in LLM item '{item.get('name', 'Unknown')}': {e}"
            )
            continue

    return valid_items if valid_items else None
