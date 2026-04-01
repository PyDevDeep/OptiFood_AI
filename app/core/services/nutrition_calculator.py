import logging
from typing import Optional

from app.core.constants import (
    ATWATER_MULTIPLIERS,
    MAX_CALORIES_PER_100G,
    MAX_MACROS_SUM_PER_100G,
    STANDARD_METRIC_UNITS,
)
from app.schemas.food import (
    FoodItemDTO,
    ItemUpdateContextDTO,
    MacrosDeltaDTO,
)

logger = logging.getLogger(__name__)


class NutritionCalculator:
    """
    Pure domain service with no infrastructure dependencies.

    Deterministic calorie formula (full Atwater):
      calories = protein×4 + fat×9 + net_carbs×4 + fiber×2 + alcohol×7
      where net_carbs = max(0, carbs - fiber)

    AI provides macros; we recalculate calories ourselves rather than trusting LLM arithmetic.
    """

    @staticmethod
    def calculate_deltas(
        context: "ItemUpdateContextDTO", new_weight: float
    ) -> tuple[dict[str, float], "MacrosDeltaDTO"]:
        """Compute new portion macros and the delta needed to update daily totals."""
        ratio = new_weight / 100.0

        new_macros = {
            "weight": new_weight,
            "cal": round(context.product_cal * ratio, 1),
            "prot": round(context.product_prot * ratio, 1),
            "fat": round(context.product_fat * ratio, 1),
            "carb": round(context.product_carb * ratio, 1),
            "fiber": round(context.product_fiber * ratio, 1),
            "alcohol": round(context.product_alcohol * ratio, 1),
        }

        deltas = MacrosDeltaDTO(
            cal=new_macros["cal"] - context.old_cal,
            prot=new_macros["prot"] - context.old_prot,
            fat=new_macros["fat"] - context.old_fat,
            carb=new_macros["carb"] - context.old_carb,
            fiber=new_macros["fiber"] - context.old_fiber,
            alcohol=new_macros["alcohol"] - context.old_alcohol,
        )

        return new_macros, deltas

    @staticmethod
    def recalculate_calories(
        protein: float,
        fat: float,
        carbs: float,
        fiber: float = 0.0,
        alcohol: float = 0.0,
    ) -> float:
        """
        Deterministic calorie calculation using the full Atwater formula.
        net_carbs = carbs - fiber (fiber is not absorbed as a carbohydrate).
        Alcohol is a separate category at 7 kcal/g.
        """
        net_carbs = max(0.0, carbs - fiber)
        return round(
            protein * ATWATER_MULTIPLIERS["protein"]
            + fat * ATWATER_MULTIPLIERS["fat"]
            + net_carbs * ATWATER_MULTIPLIERS["carbs"]
            + fiber * ATWATER_MULTIPLIERS["fiber"]
            + alcohol * ATWATER_MULTIPLIERS["alcohol"],
            1,
        )

    @staticmethod
    def calculate_macros(item: FoodItemDTO) -> dict[str, float]:
        """Calculate portion macros from a FoodItemDTO using its amount and unit."""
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
            "fiber": round(item.fiber_per_100g * multiplier, 1),
            "alcohol": round(item.alcohol_per_100g * multiplier, 1),
        }

    @staticmethod
    def calculate_custom_weight(
        product: FoodItemDTO, weight: float
    ) -> dict[str, float]:
        """Calculate macros for an arbitrary weight (grams) of the given product."""
        multiplier = weight / 100.0
        return {
            "weight": weight,
            "cal": round(product.calories_per_100g * multiplier, 1),
            "prot": round(product.protein_per_100g * multiplier, 1),
            "fat": round(product.fat_per_100g * multiplier, 1),
            "carb": round(product.carbs_per_100g * multiplier, 1),
            "fiber": round(product.fiber_per_100g * multiplier, 1),
            "alcohol": round(product.alcohol_per_100g * multiplier, 1),
        }

    @staticmethod
    def validate_atwater(item: "FoodItemDTO | dict[str, float]") -> bool:
        """Diagnostic check — sanitize_dto recalculates regardless of this result."""
        if isinstance(item, dict):
            cal = float(item.get("calories_per_100g", 0))
            prot = float(item.get("protein_per_100g", 0))
            fat = float(item.get("fat_per_100g", 0))
            carbs = float(item.get("carbs_per_100g", 0))
            fiber = float(item.get("fiber_per_100g", 0))
            alcohol = float(item.get("alcohol_per_100g", 0))
        else:
            cal = item.calories_per_100g
            prot = item.protein_per_100g
            fat = item.fat_per_100g
            carbs = item.carbs_per_100g
            fiber = item.fiber_per_100g
            alcohol = item.alcohol_per_100g

        calculated = NutritionCalculator.recalculate_calories(
            prot, fat, carbs, fiber, alcohol
        )

        if cal > 50 and calculated == 0:
            return False
        if cal > 0 and abs(cal - calculated) / cal > 0.30:
            return False
        if any(v < 0 for v in [cal, prot, fat, carbs, fiber, alcohol]):
            return False
        return True

    @staticmethod
    def sanitize_dto(
        dto: FoodItemDTO, vowels: str = "", min_name_length: int = 2
    ) -> Optional[FoodItemDTO]:
        """Validate and sanitize a FoodItemDTO; return None if it fails any check."""
        name = dto.name.lower()

        if len(name) < min_name_length:
            return None

        # Names longer than 3 chars with no vowels are gibberish (e.g. "fsdfsdf")
        if vowels and len(name) > 3:
            has_vowels = any(v in name for v in vowels)
            if not has_vowels:
                logger.error(f"Gibberish detected: '{dto.name}'. Discarded.")
                return None

        total_macros = (
            dto.protein_per_100g
            + dto.fat_per_100g
            + dto.carbs_per_100g
            + dto.alcohol_per_100g
        )
        if (
            total_macros > MAX_MACROS_SUM_PER_100G
            or dto.calories_per_100g > MAX_CALORIES_PER_100G
        ):
            return None

        dto.calories_per_100g = NutritionCalculator.recalculate_calories(
            dto.protein_per_100g,
            dto.fat_per_100g,
            dto.carbs_per_100g,
            dto.fiber_per_100g,
            dto.alcohol_per_100g,
        )
        return dto
