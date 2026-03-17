from app.core.constants import ATWATER_ERROR_MARGIN, STANDARD_METRIC_UNITS
from app.schemas.food import FoodItemDTO, MealResponseDTO, MealItemResponseDTO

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
        cls, uow, telegram_id: int, raw_items: list[FoodItemDTO]
    ) -> MealResponseDTO:
        # 1. Валідація користувача на рівні бізнес-логіки
        user = await uow.users.get_by_telegram_id(telegram_id)
        if not user:
            from app.core.exceptions import DomainError

            raise DomainError("user_not_found")

        # 2. Синхронізація продуктів через новий репозиторій
        products_map = await uow.products.get_or_create_bulk(raw_items)

        # 3. Обчислення макросів та агрегація
        meal_totals = {"cal": 0.0, "prot": 0.0, "fat": 0.0, "carb": 0.0}
        items_data = []

        for item in raw_items:
            calc = cls.calculate_macros(item)

            meal_totals["cal"] += calc["cal"]
            meal_totals["prot"] += calc["prot"]
            meal_totals["fat"] += calc["fat"]
            meal_totals["carb"] += calc["carb"]

            # Отримуємо ID продукту з мапи
            key = f"bc_{item.barcode}" if item.barcode else f"nm_{item.name}"
            db_product = products_map.get(key)
            product_id = db_product.id if db_product else None

            items_data.append(
                {
                    "product_id": product_id,
                    "name": item.name,
                    "weight": calc["weight"],
                    "cal": calc["cal"],
                    "prot": calc["prot"],
                    "fat": calc["fat"],
                    "carb": calc["carb"],
                }
            )

        if not items_data:
            from app.core.exceptions import RecognitionFailedError

            raise RecognitionFailedError("no_valid_items")

        # 4. Запис готових даних
        return await uow.meals.create_meal_with_items(user.id, meal_totals, items_data)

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
    async def update_item_weight(cls, uow, item_id: int, new_weight: float) -> MealResponseDTO:
        item_data = await uow.meals.get_item_and_product_data(item_id)
        if not item_data:
            from app.core.exceptions import DomainError

            raise DomainError("data_integrity_error")

        # Створюємо DTO на льоту для дотримання типізації
        dummy_dto = FoodItemDTO(
            name=item_data["food_name"],
            brand=None,
            calories_per_100g=item_data["product_cal"],
            protein_per_100g=item_data["product_prot"],
            fat_per_100g=item_data["product_fat"],
            carbs_per_100g=item_data["product_carb"],
            source="ai",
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

        return await uow.meals.get_full_meal(item_data["meal_id"])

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
        cls, uow, telegram_id: int, product_info: dict, weight: float
    ) -> MealResponseDTO:
        from app.schemas.food import FoodItemDTO

        product_dto = FoodItemDTO(**product_info)
        calc = cls.calculate_custom_weight(product_dto, weight)

        user = await uow.users.get_by_telegram_id(telegram_id)
        if not user:
            from app.core.exceptions import DomainError

            raise DomainError("user_not_found")

        # Перевіряємо/створюємо продукт
        products_map = await uow.products.get_or_create_bulk([product_dto])
        key = (
            f"bc_{product_dto.barcode}"
            if product_dto.barcode
            else f"nm_{product_dto.name}"
        )
        db_product = products_map.get(key)
        product_id = db_product.id if db_product else None

        meal_totals = {
            "cal": calc["cal"],
            "prot": calc["prot"],
            "fat": calc["fat"],
            "carb": calc["carb"],
        }

        items_data = [
            {
                "product_id": product_id,
                "name": product_dto.name,
                "weight": calc["weight"],
                "cal": calc["cal"],
                "prot": calc["prot"],
                "fat": calc["fat"],
                "carb": calc["carb"],
            }
        ]

        return await uow.meals.create_meal_with_items(user.id, meal_totals, items_data)
