from app.core.constants import ATWATER_ERROR_MARGIN, STANDARD_METRIC_UNITS
from app.core.exceptions import DomainError, RecognitionFailedError
from app.infrastructure.database.uow import UnitOfWork


class NutritionService:
    """
    Ізольована бізнес-логіка, тільки розрахунки макросів.
    """

    @staticmethod
    def calculate_macros(item: dict) -> dict:
        amount = float(item.get("amount", 1.0))
        unit = item.get("unit", "г").lower()

        # Розумні дефолти, якщо LLM або парсер не дали кількість
        if "amount" in item:
            amount = float(item["amount"])
        else:
            amount = 1.0 if unit not in STANDARD_METRIC_UNITS else 100.0

        if unit in STANDARD_METRIC_UNITS:
            weight = round(amount, 1)
        else:
            grams_per_unit = float(item.get("grams_per_unit", 100.0))
            weight = round(amount * grams_per_unit, 1)

        multiplier = weight / 100.0

        return {
            "weight": weight,
            "cal": round(item.get("calories_per_100g", 0) * multiplier, 1),
            "prot": round(item.get("protein_per_100g", 0) * multiplier, 1),
            "fat": round(item.get("fat_per_100g", 0) * multiplier, 1),
            "carb": round(item.get("carbs_per_100g", 0) * multiplier, 1),
        }

    @classmethod
    async def process_and_save_meal(
        cls, telegram_id: int, raw_items: list, uow: UnitOfWork
    ) -> dict:
        processed_items = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            calculated = cls.calculate_macros(item)
            processed_item = {**item, **calculated}
            processed_items.append(processed_item)

        if not processed_items:
            raise RecognitionFailedError("no_valid_items")

        # Репозиторій тепер повертає чистий DTO без "status"
        return await uow.meals.save_calculated_items(telegram_id, processed_items)

    @staticmethod
    def calculate_custom_weight(product: dict, weight: float) -> dict:
        multiplier = weight / 100.0
        return {
            "weight": weight,
            "cal": round(product["calories_per_100g"] * multiplier, 1),
            "prot": round(product["protein_per_100g"] * multiplier, 1),
            "fat": round(product["fat_per_100g"] * multiplier, 1),
            "carb": round(product["carbs_per_100g"] * multiplier, 1),
        }

    @classmethod
    async def update_item_weight(
        cls, item_id: int, new_weight: float, uow: UnitOfWork
    ) -> dict:
        item_data = await uow.meals.get_item_and_product_data(item_id)
        if not item_data:
            raise DomainError("data_integrity_error")

        calc = cls.calculate_custom_weight(
            {
                "calories_per_100g": item_data["product_cal"],
                "protein_per_100g": item_data["product_prot"],
                "fat_per_100g": item_data["product_fat"],
                "carbs_per_100g": item_data["product_carb"],
            },
            new_weight,
        )

        deltas = {
            "cal": calc["cal"] - item_data["old_cal"],
            "prot": calc["prot"] - item_data["old_prot"],
            "fat": calc["fat"] - item_data["old_fat"],
            "carb": calc["carb"] - item_data["old_carb"],
        }

        await uow.meals.apply_weight_update(
            item_id=item_id,
            meal_id=item_data["meal_id"],
            new_item_macros=calc,
            deltas=deltas,
        )

        # Чистий DTO
        return {
            "food_name": item_data["food_name"],
            "new_weight": new_weight,
            "new_cal": calc["cal"],
        }

    @staticmethod
    def validate_atwater(item: dict) -> bool:
        try:
            cal = float(item.get("calories_per_100g", 0))
            prot = float(item.get("protein_per_100g", 0))
            fat = float(item.get("fat_per_100g", 0))
            carb = float(item.get("carbs_per_100g", 0))
        except (ValueError, TypeError):
            return False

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

    @classmethod
    async def save_custom_weight(
        cls, telegram_id: int, product_info: dict, weight: float, uow: UnitOfWork
    ) -> dict:
        calc = cls.calculate_custom_weight(product_info, weight)
        return await uow.meals.save_custom_weight_meal(telegram_id, product_info, calc)
