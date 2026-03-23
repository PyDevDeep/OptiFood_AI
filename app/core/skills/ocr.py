import logging
from typing import Optional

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
    """
    Аналіз фото через єдиний AIService із захистом від галюцинацій.

    ФІКС 1: source="openai_vision" (було "openai_text" — copy-paste bug).
    ФІКС 2: замість hard-drop при провалі Atwater — делегуємо до
             NutritionCalculator.sanitize_dto, який застосовує soft fix
             (перераховує calories_per_100g) і відкидає лише фізично
             неможливі продукти. Поведінка тепер ідентична text pipeline.
    """
    prompt = NUTRITION_VISION_PROMPT.format(user_language=user_language)

    data = await AIService.analyze_image(prompt=prompt, image_bytes=image_bytes)
    if not data or not data.get("items"):
        return None

    valid_items = []
    for item in data["items"]:
        try:
            # 1. Жорстка типізація
            dto = FoodItemDTO(
                **item, source="openai_vision"
            )  # ФІКС: було "openai_text"

            # 2. Антигалюцинатор — ідентична поведінка з text pipeline
            sanitized = NutritionCalculator.sanitize_dto(dto, vowels, min_name_length)
            if sanitized is None:
                continue  # фізичні межі порушено — відкидаємо

            valid_items.append(sanitized)

        except ValidationError:
            logger.error(
                f"❌ Pydantic Validation Error in Vision item '{item.get('name', 'Unknown')}'"
            )
            continue

    return valid_items if valid_items else None
