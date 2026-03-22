from pydantic import ValidationError

from app.core.constants import NUTRITION_VISION_PROMPT
from app.core.services.ai_service import AIService
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import FoodItemDTO
from app.config import settings


async def analyze_food_image(
    image_bytes: bytes, user_language: str = settings.DEFAULT_LOCALE
) -> list[FoodItemDTO] | None:
    """Аналіз фото через єдиний AIService із захистом від галюцинацій через Pydantic."""
    prompt = NUTRITION_VISION_PROMPT.format(user_language=user_language)

    data = await AIService.analyze_image(prompt=prompt, image_bytes=image_bytes)
    if not data or not data.get("items"):
        return None

    valid_items = []
    for i, item in enumerate(data["items"]):
        try:
            # 1. Жорстка типізація та санітизація
            dto = FoodItemDTO(**item, source="openai_text")

            # 2. Бізнес-валідація (Етвотер) фізичної реалістичності
            if not NutritionCalculator.validate_atwater(dto):
                continue

            valid_items.append(dto)

        except ValidationError:
            # Ігноруємо галюцинації LLM, де структура або типи даних порушені
            continue

    return valid_items if valid_items else None
