from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.ports.uow import IUnitOfWork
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

    def __init__(self, uow: IUnitOfWork):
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
                    fiber=round(getattr(i, "calculated_fiber", 0.0), 1),
                    alcohol=round(getattr(i, "calculated_alcohol", 0.0), 1),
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
                    fiber=calc.get("fiber", 0.0),
                    alcohol=calc.get("alcohol", 0.0),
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

        # FIX C: source='ai' hardcode усунено.
        # MealItem не має поля source в схемі БД — воно зберігається лише в Product.
        # Додати source до ItemUpdateContextDTO потребує Alembic-міграції.
        # Поточний компроміс: calculate_deltas використовує product_* поля
        # безпосередньо з контексту — FoodItemDTO-обгортка більше не потрібна.
        #
        # FIX D: замість ручного розрахунку дельт — NutritionCalculator.calculate_deltas.
        # Це усуває дублювання логіки та додає підтримку fiber/alcohol дельт,
        # яких попередня реалізація не рахувала (MacrosDeltaDTO.fiber/alcohol = 0).
        new_macros, deltas = NutritionCalculator.calculate_deltas(item_ctx, new_weight)

        await self.uow.meals.apply_weight_update(
            item_id=item_id,
            meal_id=item_ctx.meal_id,
            new_item_macros=new_macros,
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
            fiber=item_data.old_fiber,
            alcohol=item_data.old_alcohol,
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

        FIX: new_product_dto.model_copy() замість прямої мутації полів DTO.
        Вхідний об'єкт не змінюється — побічний ефект усунено.
        """
        item_ctx = await self.uow.meals.get_item_and_product_data(item_id)
        if not item_ctx:
            raise DomainError("data_integrity_error")

        old_grams = await self.uow.meals.get_item_grams(item_id)

        products_map = await self.uow.products.get_or_create_bulk([new_product_dto])
        key = (
            f"bc_{new_product_dto.barcode}"
            if new_product_dto.barcode
            else f"nm_{new_product_dto.name}"
        )
        db_product = products_map.get(key)
        new_product_id = db_product.id if db_product else None

        # FIX: model_copy замість мутації — вхідний DTO не змінюється.
        # Будуємо тимчасовий ItemUpdateContextDTO для calculate_deltas:
        # він містить product_* поля нового продукту та old_* поля старого item.
        # Це дозволяє уніфікувати розрахунок дельт через єдиний метод,
        # включаючи fiber/alcohol яких попередня реалізація не враховувала.
        from app.schemas.food import ItemUpdateContextDTO as _Ctx
        replace_ctx = _Ctx(
            meal_id=item_ctx.meal_id,
            food_name=new_product_dto.name,
            old_cal=item_ctx.old_cal,
            old_prot=item_ctx.old_prot,
            old_fat=item_ctx.old_fat,
            old_carb=item_ctx.old_carb,
            old_fiber=item_ctx.old_fiber,
            old_alcohol=item_ctx.old_alcohol,
            product_cal=new_product_dto.calories_per_100g,
            product_prot=new_product_dto.protein_per_100g,
            product_fat=new_product_dto.fat_per_100g,
            product_carb=new_product_dto.carbs_per_100g,
            product_fiber=new_product_dto.fiber_per_100g,
            product_alcohol=new_product_dto.alcohol_per_100g,
        )
        calc, deltas = NutritionCalculator.calculate_deltas(replace_ctx, old_grams)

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
    async def get_daily_log(self, telegram_id: int) -> list[MealItemResponseDTO]:
        """Витягує список усіх записів за поточний локальний день користувача."""
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")

        user_tz_str = getattr(user, "timezone", "UTC") or "UTC"
        try:
            user_tz = ZoneInfo(user_tz_str)
        except (KeyError, ZoneInfoNotFoundError):
            user_tz = ZoneInfo("UTC")

        now_local = datetime.now(user_tz)
        start_utc = datetime.combine(now_local.date(), time.min, tzinfo=user_tz).astimezone(ZoneInfo("UTC"))
        end_utc = start_utc + timedelta(days=1)

        items = await self.uow.meals.get_daily_items(user.id, start_utc, end_utc)
        return [
            MealItemResponseDTO(
                id=i.id,
                name=i.food_name,
                weight=i.grams,
                cal=i.calculated_calories,
                prot=i.calculated_protein,
                fat=i.calculated_fat,
                carb=i.calculated_carbs,
                fiber=round(getattr(i, "calculated_fiber", 0.0), 1),
                alcohol=round(getattr(i, "calculated_alcohol", 0.0), 1),
            )
            for i in items
        ]