import logging
from typing import Optional

from app.core.constants import (
    ATWATER_ERROR_MARGIN,
    ATWATER_MULTIPLIERS,
    MAX_CALORIES_PER_100G,
    MAX_MACROS_SUM_PER_100G,
    STANDARD_METRIC_UNITS,
)
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


class NutritionCalculator:
    """Чистий доменний сервіс. Жодних залежностей від infrastructure."""

    @staticmethod
    def calculate_macros(item: FoodItemDTO) -> dict:
        amount = item.amount
        unit = item.unit.lower()
        weight = (
            round(amount, 1)
            if unit in STANDARD_METRIC_UNITS
            else round(amount * item.grams_per_unit, 1)
        )
        multiplier = weight / 100.0

        return {
            "weight": weight,
            "cal": round(item.calories_per_100g * multiplier, 1),
            "prot": round(item.protein_per_100g * multiplier, 1),
            "fat": round(item.fat_per_100g * multiplier, 1),
            "carb": round(item.carbs_per_100g * multiplier, 1),
        }

    @staticmethod
    def calculate_custom_weight(product: FoodItemDTO, weight: float) -> dict:
        multiplier = weight / 100.0
        return {
            "weight": weight,
            "cal": round(product.calories_per_100g * multiplier, 1),
            "prot": round(product.protein_per_100g * multiplier, 1),
            "fat": round(product.fat_per_100g * multiplier, 1),
            "carb": round(product.carbs_per_100g * multiplier, 1),
        }

    @staticmethod
    def validate_atwater(item: FoodItemDTO | dict) -> bool:
        if isinstance(item, dict):
            cal = float(item.get("calories_per_100g", 0))
            prot = float(item.get("protein_per_100g", 0))
            fat = float(item.get("fat_per_100g", 0))
            carb = float(item.get("carbs_per_100g", 0))
        else:
            cal = item.calories_per_100g
            prot = item.protein_per_100g
            fat = item.fat_per_100g
            carb = item.carbs_per_100g

        calculated_cal = (prot * 4) + (carb * 4) + (fat * 9)

        if cal > 50 and calculated_cal == 0:
            return False

        if cal > 0:
            error_margin = abs(cal - calculated_cal) / cal
            if error_margin > ATWATER_ERROR_MARGIN:
                return False

        if any(v < 0 for v in [cal, prot, fat, carb]):
            return False

        return True

    @staticmethod
    def sanitize_dto(dto: FoodItemDTO) -> Optional[FoodItemDTO]:
        """
        Єдина точка антигалюцинатора для обох pipeline (text та vision).

        Дворівнева валідація згідно з архітектурним планом:
          Рівень 1 — фізичні ліміти: якщо сума макросів > 105г/100г або
                     калорійність > 950 ккал — продукт фізично неможливий,
                     повертаємо None (відкидаємо).
          Рівень 2 — формула Атватера: якщо відхилення > 30% —
                     перераховуємо calories_per_100g за формулою.
                     Продукт НЕ відкидається, макроси вважаємо достовірними.

        Повертає виправлений DTO або None якщо порушено фізичні межі.
        Логіка перерахунку більше не дублюється в skills.
        """
        total_macros = dto.protein_per_100g + dto.fat_per_100g + dto.carbs_per_100g

        # Рівень 1: фізичні межі — hard reject
        if (
            total_macros > MAX_MACROS_SUM_PER_100G
            or dto.calories_per_100g > MAX_CALORIES_PER_100G
        ):
            logger.error(
                f"❌ LLM Hallucination [physical limits]: '{dto.name}' — "
                f"macros sum={total_macros:.1f}g, kcal={dto.calories_per_100g:.1f}. Discarded."
            )
            return None

        # Рівень 2: Atwater — soft fix
        if not NutritionCalculator.validate_atwater(dto):
            corrected_cal = round(
                (dto.protein_per_100g * ATWATER_MULTIPLIERS["protein"])
                + (dto.fat_per_100g * ATWATER_MULTIPLIERS["fat"])
                + (dto.carbs_per_100g * ATWATER_MULTIPLIERS["carbs"]),
                1,
            )
            logger.warning(
                f"⚠️ Atwater discrepancy for '{dto.name}': "
                f"declared={dto.calories_per_100g:.1f} → corrected={corrected_cal:.1f} kcal."
            )
            dto.calories_per_100g = corrected_cal

        return dto
