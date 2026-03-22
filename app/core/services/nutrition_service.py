from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import (
    FoodItemDTO,
    MacrosDeltaDTO,
    MealCreateDTO,
    MealItemDTO,
    MealItemResponseDTO,
    MealResponseDTO,
)


class MealService:
    """Application Service. Керує транзакціями та оркеструє домен."""

    def __init__(self, uow):
        self.uow = uow

    @staticmethod
    def _map_meal_to_dto(meal) -> MealResponseDTO:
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

    async def get_meal(self, meal_id: int) -> MealResponseDTO:
        """
        Публічний метод для отримання DTO прийому їжі за ID.
        Інкапсулює роботу з ORM-сутностями та мапінгом.
        """
        meal_orm = await self.uow.meals.get_full_meal(meal_id)
        return self._map_meal_to_dto(meal_orm)

    async def process_and_save_meal(
        self, user_id: int, raw_items: list[FoodItemDTO]
    ) -> MealResponseDTO:
        products_map = await self.uow.products.get_or_create_bulk(raw_items)

        meal_dto = MealCreateDTO(
            user_id=user_id,
            total_calories=0.0,
            total_protein=0.0,
            total_fat=0.0,
            total_carbs=0.0,
            items=[],
        )

        for item in raw_items:
            calc = NutritionCalculator.calculate_macros(item)

            meal_dto.total_calories += calc["cal"]
            meal_dto.total_protein += calc["prot"]
            meal_dto.total_fat += calc["fat"]
            meal_dto.total_carbs += calc["carb"]

            key = f"bc_{item.barcode}" if item.barcode else f"nm_{item.name}"
            db_product = products_map.get(key)
            product_id = db_product.id if db_product else None

            meal_dto.items.append(
                MealItemDTO(
                    product_id=product_id,
                    name=item.name,
                    grams=calc["weight"],
                    calories=calc["cal"],
                    protein=calc["prot"],
                    fat=calc["fat"],
                    carbs=calc["carb"],
                    source=item.source,
                )
            )

        if not meal_dto.items:
            raise RecognitionFailedError("no_valid_items")

        meal_orm = await self.uow.meals.create_meal_with_items(meal_dto)
        return self._map_meal_to_dto(meal_orm)

    async def update_item_weight(
        self, user_id: int, item_id: int, new_weight: float
    ) -> MealResponseDTO:
        item_ctx = await self.uow.meals.get_item_and_product_data(item_id)
        if not item_ctx:
            raise DomainError("data_integrity_error")

        base_product_dto = FoodItemDTO(
            name=item_ctx.food_name,
            brand=None,
            calories_per_100g=item_ctx.product_cal,
            protein_per_100g=item_ctx.product_prot,
            fat_per_100g=item_ctx.product_fat,
            carbs_per_100g=item_ctx.product_carb,
            source="ai",
        )

        calc = NutritionCalculator.calculate_custom_weight(base_product_dto, new_weight)

        deltas = MacrosDeltaDTO(
            cal=calc["cal"] - item_ctx.old_cal,
            prot=calc["prot"] - item_ctx.old_prot,
            fat=calc["fat"] - item_ctx.old_fat,
            carb=calc["carb"] - item_ctx.old_carb,
        )

        await self.uow.meals.apply_weight_update(
            item_id=item_id,
            meal_id=item_ctx.meal_id,
            new_item_macros=calc,
            deltas=deltas,
        )

        meal_orm = await self.uow.meals.get_full_meal(item_ctx.meal_id)
        return self._map_meal_to_dto(meal_orm)

    async def delete_item(self, user_id: int, item_id: int) -> MealResponseDTO | None:
        """Видаляє продукт. Повертає оновлений DTO або None, якщо прийом їжі став порожнім."""
        item_data = await self.uow.meals.get_item_and_product_data(item_id)
        if not item_data:
            raise DomainError("data_integrity_error")

        deltas = MacrosDeltaDTO(
            cal=item_data.old_cal,
            prot=item_data.old_prot,
            fat=item_data.old_fat,
            carb=item_data.old_carb,
        )
        meal_id = item_data.meal_id

        await self.uow.meals.remove_item(item_id, meal_id, deltas)

        meal_orm = await self.uow.meals.get_full_meal(meal_id)
        if not meal_orm.items:
            await self.uow.meals.delete_meal(meal_id)
            return None

        return self._map_meal_to_dto(meal_orm)

    async def save_custom_weight(
        self, user_id: int, product_dto: FoodItemDTO, weight: float
    ) -> MealResponseDTO:

        calc = NutritionCalculator.calculate_custom_weight(product_dto, weight)

        products_map = await self.uow.products.get_or_create_bulk([product_dto])
        key = (
            f"bc_{product_dto.barcode}"
            if product_dto.barcode
            else f"nm_{product_dto.name}"
        )
        db_product = products_map.get(key)
        product_id = db_product.id if db_product else None

        meal_dto = MealCreateDTO(
            user_id=user_id,
            total_calories=calc["cal"],
            total_protein=calc["prot"],
            total_fat=calc["fat"],
            total_carbs=calc["carb"],
            items=[
                MealItemDTO(
                    product_id=product_id,
                    name=product_dto.name,
                    grams=calc["weight"],
                    calories=calc["cal"],
                    protein=calc["prot"],
                    fat=calc["fat"],
                    carbs=calc["carb"],
                    source=product_dto.source,
                )
            ],
        )

        meal_orm = await self.uow.meals.create_meal_with_items(meal_dto)
        return self._map_meal_to_dto(meal_orm)

    async def replace_item_product(
        self,
        user_id: int,
        item_id: int,
        new_product_dto: FoodItemDTO,
    ) -> MealResponseDTO:
        """
        Замінює продукт у існуючому MealItem та перераховує нутрієнти.
        Стара вага порції зберігається — змінюється лише продукт.
        """
        # 1. Дістаємо поточний стан item через NamedTuple/dataclass (атрибути, не dict-ключі)
        item_ctx = await self.uow.meals.get_item_and_product_data(item_id)
        if not item_ctx:
            raise DomainError("data_integrity_error")

        # 2. Дістаємо актуальну вагу порції в грамах
        old_grams = await self.uow.meals.get_item_grams(item_id)

        # 3. Знаходимо або створюємо Product для нового продукту
        products_map = await self.uow.products.get_or_create_bulk([new_product_dto])
        key = (
            f"bc_{new_product_dto.barcode}"
            if new_product_dto.barcode
            else f"nm_{new_product_dto.name}"
        )
        db_product = products_map.get(key)
        new_product_id = db_product.id if db_product else None

        # 4. Перераховуємо макроси зі старою вагою, але новим продуктом
        new_product_dto.amount = old_grams
        new_product_dto.unit = "г"
        calc = NutritionCalculator.calculate_macros(new_product_dto)

        # 5. Рахуємо дельти відносно старих значень item (через атрибути NamedTuple)
        deltas = MacrosDeltaDTO(
            cal=calc["cal"] - item_ctx.old_cal,
            prot=calc["prot"] - item_ctx.old_prot,
            fat=calc["fat"] - item_ctx.old_fat,
            carb=calc["carb"] - item_ctx.old_carb,
        )

        # 6. Зберігаємо: оновлюємо product_id, food_name та перераховані макроси
        await self.uow.meals.replace_item_product(
            item_id=item_id,
            new_product_id=new_product_id,
            new_food_name=new_product_dto.name,
            new_macros=calc,
            deltas=deltas,
            meal_id=item_ctx.meal_id,
        )

        meal_orm = await self.uow.meals.get_full_meal(item_ctx.meal_id)
        return self._map_meal_to_dto(meal_orm)
