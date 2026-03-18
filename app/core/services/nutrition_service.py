from app.core.constants import ATWATER_ERROR_MARGIN, STANDARD_METRIC_UNITS
from app.core.exceptions import RecognitionFailedError
from app.schemas.food import FoodItemDTO, MealItemResponseDTO, MealResponseDTO


class NutritionCalculator:
    """Чистий доменний сервіс. Тільки розрахунки."""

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


class MealService:
    """Application Service. Керує транзакціями та оркеструє домен."""

    def __init__(self, uow):
        self.uow = uow

    @staticmethod
    def _map_meal_to_dto(meal) -> MealResponseDTO:
        """Перетворює ORM модель Meal у DTO."""
        return MealResponseDTO(
            meal_id=meal.id,
            total_calories=round(meal.total_calories, 1),
            total_protein=round(meal.total_protein, 1),
            total_fat=round(meal.total_fat, 1),
            total_carbs=round(meal.total_carbs, 1),
            items=[
                MealItemResponseDTO(
                    id=i.id,
                    name=i.food_name,
                    weight=i.grams,
                    cal=i.calculated_calories,
                    prot=i.calculated_protein,
                    fat=i.calculated_fat,
                    carb=i.calculated_carbs,
                )
                for i in meal.items
            ],
        )

    async def process_and_save_meal(
        self, user_id: int, raw_items: list[FoodItemDTO]
    ) -> MealResponseDTO:
        # Зверни увагу: user_id (внутрішній), а не telegram_id.
        # Контролер (handler) має дістати юзера і передати його ID сюди.

        items_dicts = [item.model_dump() for item in raw_items]
        products_map = await self.uow.products.get_or_create_bulk(items_dicts)

        meal_totals = {"cal": 0.0, "prot": 0.0, "fat": 0.0, "carb": 0.0}
        items_data = []

        for item in raw_items:
            # Виклик ЧИСТОГО калькулятора
            calc = NutritionCalculator.calculate_macros(item)

            meal_totals["cal"] += calc["cal"]
            meal_totals["prot"] += calc["prot"]
            meal_totals["fat"] += calc["fat"]
            meal_totals["carb"] += calc["carb"]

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
            raise RecognitionFailedError("no_valid_items")

        meal_orm = await self.uow.meals.create_meal_with_items(
            user_id, meal_totals, items_data
        )
        return self._map_meal_to_dto(meal_orm)

    async def update_item_weight(
        self, user_id: int, item_id: int, new_weight: float
    ) -> MealResponseDTO:
        # 1. Запит до БД
        item_data = await self.uow.meals.get_item_and_product_data(item_id)
        if not item_data:
            from app.core.exceptions import DomainError

            raise DomainError("data_integrity_error")

        # 2. Формуємо DTO для чистого калькулятора
        from app.schemas.food import FoodItemDTO

        dummy_dto = FoodItemDTO(
            name=item_data["food_name"],
            brand=None,
            calories_per_100g=item_data["product_cal"],
            protein_per_100g=item_data["product_prot"],
            fat_per_100g=item_data["product_fat"],
            carbs_per_100g=item_data["product_carb"],
            source="ai",
        )

        # 3. Викликаємо чисту математику (Domain Service)
        calc = NutritionCalculator.calculate_custom_weight(dummy_dto, new_weight)

        deltas = {
            "cal": calc["cal"] - item_data["old_cal"],
            "prot": calc["prot"] - item_data["old_prot"],
            "fat": calc["fat"] - item_data["old_fat"],
            "carb": calc["carb"] - item_data["old_carb"],
        }

        # 4. Запис у БД
        await self.uow.meals.apply_weight_update(
            item_id=item_id,
            meal_id=item_data["meal_id"],
            new_item_macros=calc,
            deltas=deltas,
        )

        # 5. Мапінг результату
        meal_orm = await self.uow.meals.get_full_meal(item_data["meal_id"])
        return self._map_meal_to_dto(meal_orm)

    async def save_custom_weight(
        self, user_id: int, product_info: dict, weight: float
    ) -> MealResponseDTO:
        from app.schemas.food import FoodItemDTO

        product_dto = FoodItemDTO.model_validate(product_info)

        # 1. Викликаємо чисту математику (Domain Service)
        calc = NutritionCalculator.calculate_custom_weight(product_dto, weight)

        # 2. Робота з інфраструктурою (БД)
        products_map = await self.uow.products.get_or_create_bulk(
            [product_dto.model_dump()]
        )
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

        # 3. Транзакція збереження та мапінг
        meal_orm = await self.uow.meals.create_meal_with_items(
            user_id, meal_totals, items_data
        )
        return self._map_meal_to_dto(meal_orm)
