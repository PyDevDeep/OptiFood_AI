from app.core.constants import ATWATER_ERROR_MARGIN, STANDARD_METRIC_UNITS
from app.schemas.food import FoodItemDTO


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
        # Адаптація методу для підтримки DTO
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
