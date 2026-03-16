from app.core.constants import ATWATER_ERROR_MARGIN, STANDARD_METRIC_UNITS
from app.core.exceptions import DomainError
from app.schemas.food import FoodItemDTO


class NutritionService:
    """
    Ізольована бізнес-логіка, тільки розрахунки макросів.
    """

    @staticmethod
    def calculate_macros(item: FoodItemDTO) -> dict:
        # Більше жодних .get() та ручного приведення типів.
        # Дані гарантовано існують і мають правильний тип.
        amount = item.amount
        unit = item.unit.lower()

        if unit in STANDARD_METRIC_UNITS:
            weight = round(amount, 1)
        else:
            weight = round(amount * item.grams_per_unit, 1)

        multiplier = weight / 100.0

        return {
            "weight": weight,
            "cal": round(item.calories_per_100g * multiplier, 1),
            "prot": round(item.protein_per_100g * multiplier, 1),
            "fat": round(item.fat_per_100g * multiplier, 1),
            "carb": round(item.carbs_per_100g * multiplier, 1),
        }

    @classmethod
    async def process_and_save_meal(
        cls, telegram_id: int, raw_items: list[FoodItemDTO]
    ) -> dict:
        processed_items = []
        for item in raw_items:
            # item гарантовано є FoodItemDTO, жодних isinstance
            calculated = cls.calculate_macros(item)
            # Формуємо кортеж для репозиторію: (FoodItemDTO, dict)
            processed_items.append((item, calculated))

        if not processed_items:
            from app.core.exceptions import RecognitionFailedError

            raise RecognitionFailedError("no_valid_items")

        from app.infrastructure.database.session import AsyncSessionLocal
        from app.infrastructure.database.uow import UnitOfWork

        async with UnitOfWork(AsyncSessionLocal) as uow:
            return await uow.meals.save_calculated_items(telegram_id, processed_items)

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

    @classmethod
    async def update_item_weight(cls, item_id: int, new_weight: float) -> dict:
        from app.infrastructure.database.session import AsyncSessionLocal
        from app.infrastructure.database.uow import UnitOfWork

        async with UnitOfWork(AsyncSessionLocal) as uow:
            item_data = await uow.meals.get_item_and_product_data(item_id)
            if not item_data:
                raise DomainError("data_integrity_error")

            # Створюємо DTO на льоту для дотримання типізації
            dummy_dto = FoodItemDTO(
                name=item_data["food_name"],
                brand=None,
                calories_per_100g=item_data["product_cal"],
                protein_per_100g=item_data["product_prot"],
                fat_per_100g=item_data["product_fat"],
                carbs_per_100g=item_data["product_carb"],
                source="ai",  # <--- Обов'язкове поле для Pydantic
            )
            calc = cls.calculate_custom_weight(dummy_dto, new_weight)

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

            return {
                "food_name": item_data["food_name"],
                "new_weight": new_weight,
                "new_cal": calc["cal"],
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

    @classmethod
    async def save_custom_weight(
        cls, telegram_id: int, product_info: dict, weight: float
    ) -> dict:
        from app.infrastructure.database.session import AsyncSessionLocal
        from app.infrastructure.database.uow import UnitOfWork
        from app.schemas.food import FoodItemDTO

        # Відновлюємо DTO зі словника, що прийшов з Redis FSM
        product_dto = FoodItemDTO(**product_info)

        calc = cls.calculate_custom_weight(product_dto, weight)

        async with UnitOfWork(AsyncSessionLocal) as uow:
            return await uow.meals.save_custom_weight_meal(
                telegram_id, product_dto, calc
            )
