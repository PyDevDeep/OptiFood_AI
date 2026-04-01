import logging

from pydantic import ValidationError

from app.config import settings
from app.core.constants import NUTRITION_VISION_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


async def analyze_food_image(
    image_bytes: bytes,
    user_language: str = settings.DEFAULT_LOCALE,
    vowels: str = "",
    min_name_length: int = 2,
) -> list[FoodItemDTO] | None:
    """Send an image to the vision LLM, validate each item, and return sanitized FoodItemDTOs."""
    prompt = NUTRITION_VISION_PROMPT.format(user_language=user_language)

    data = await AIService.analyze_image(prompt=prompt, image_bytes=image_bytes)
    if not data or not data.get("items"):
        return None

    valid_items: list[FoodItemDTO] = []
    for item in data["items"]:
        try:
            dto = FoodItemDTO(**item, source="openai_vision")
            sanitized = NutritionCalculator.sanitize_dto(dto, vowels, min_name_length)
            if sanitized is None:
                continue  # physical limits violated — discard

            valid_items.append(sanitized)

        except ValidationError:
            logger.error(
                f"Pydantic validation error in Vision item '{item.get('name', 'Unknown')}'"
            )
            continue

    return valid_items if valid_items else None
