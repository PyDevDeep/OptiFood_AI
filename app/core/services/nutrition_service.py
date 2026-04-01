"""MealService — unified API on telegram_id; handlers have no knowledge of internal IDs."""

from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.exceptions import (
    AccessDeniedError,
    DomainError,
    ItemNotFoundError,
    MealNotFoundError,
    RecognitionFailedError,
    UserNotFoundError,
)
from app.core.ports.uow import IUnitOfWork
from app.core.services.nutrition_calculator import NutritionCalculator
from app.schemas.food import (
    FoodItemDTO,
    ItemUpdateContextDTO,
    MacrosDeltaDTO,
    MealCreateDTO,
    MealItemDTO,
    MealItemResponseDTO,
    MealResponseDTO,
)

if TYPE_CHECKING:
    from app.infrastructure.database.models import Meal, MealItem, UserModel


class MealService:
    """
    Application service for managing meals.

    - Public API accepts only telegram_id (internal ID is fully encapsulated).
    - Every item operation verifies ownership (IDOR protection).
    - Single responsibility: transaction orchestration and delegation to Calculator.
    """

    def __init__(self, uow: IUnitOfWork) -> None:
        self.uow = uow

    # ── PRIVATE: Resolution and validation ────────────────────────────────────

    async def _resolve_user(self, telegram_id: int) -> "UserModel":
        """Resolve telegram_id to a UserModel; raise UserNotFoundError if absent."""
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise UserNotFoundError(telegram_id)
        return user

    async def _verify_item_ownership(
        self, user_internal_id: int, item_id: int
    ) -> ItemUpdateContextDTO:
        """
        Load ItemUpdateContextDTO and verify the item belongs to the user (IDOR protection).

        user_id is returned alongside the DTO via a JOIN in the repository,
        so no extra get_full_meal query is needed.
        """
        item_ctx = await self.uow.meals.get_item_and_product_data(item_id)
        if not item_ctx:
            raise ItemNotFoundError(item_id)

        if item_ctx.user_id != user_internal_id:
            raise AccessDeniedError()

        return item_ctx

    def _get_user_timezone(self, user: "UserModel") -> ZoneInfo:
        """Return the user's timezone, falling back to UTC if invalid."""
        tz_str: str = getattr(user, "timezone", None) or "UTC"
        try:
            return ZoneInfo(tz_str)
        except (KeyError, ZoneInfoNotFoundError):
            return ZoneInfo("UTC")

    # ── PRIVATE: Mapping ──────────────────────────────────────────────────────

    @staticmethod
    def _map_item_to_response(item: "MealItem") -> MealItemResponseDTO:
        """Map a MealItem ORM object to MealItemResponseDTO."""
        return MealItemResponseDTO(
            id=item.id,
            name=item.food_name,
            weight=item.grams,
            cal=item.calculated_calories,
            prot=item.calculated_protein,
            fat=item.calculated_fat,
            carb=item.calculated_carbs,
            fiber=round(float(getattr(item, "calculated_fiber", 0.0)), 1),
            alcohol=round(float(getattr(item, "calculated_alcohol", 0.0)), 1),
        )

    @classmethod
    def _map_meal_to_dto(cls, meal: "Meal") -> MealResponseDTO:
        """Map a Meal ORM object to MealResponseDTO."""
        return MealResponseDTO(
            meal_id=meal.id,
            total_calories=round(meal.total_calories, 1),
            total_protein=round(meal.total_protein, 1),
            total_fat=round(meal.total_fat, 1),
            total_carbs=round(meal.total_carbs, 1),
            items=[cls._map_item_to_response(i) for i in meal.items],
        )

    # ── PUBLIC API: all methods accept telegram_id ────────────────────────────

    async def get_meal(self, telegram_id: int, meal_id: int) -> MealResponseDTO:
        """
        Fetch a meal by ID with ownership verification.

        Raises:
            UserNotFoundError: user does not exist
            DomainError("meal_not_found"): meal does not exist
            DomainError("access_denied"): meal belongs to another user
        """
        user = await self._resolve_user(telegram_id)
        meal = await self.uow.meals.get_full_meal(meal_id)

        if not meal:
            raise DomainError("meal_not_found")
        if meal.user_id != user.id:
            raise DomainError("access_denied")

        return self._map_meal_to_dto(meal)

    async def process_and_save_meal(
        self, telegram_id: int, raw_items: list[FoodItemDTO]
    ) -> MealResponseDTO:
        """Process and save a new meal from a list of recognized food items."""
        user = await self._resolve_user(telegram_id)

        products_map = await self.uow.products.get_or_create_bulk(raw_items)

        meal_dto = MealCreateDTO(
            user_id=user.id,  # Internal ID used only here, inside the service
            total_calories=0.0,
            total_protein=0.0,
            total_fat=0.0,
            total_carbs=0.0,
            items=[],
        )

        for item in raw_items:
            calc: dict[str, float] = NutritionCalculator.calculate_macros(item)

            meal_dto.total_calories += calc["cal"]
            meal_dto.total_protein += calc["prot"]
            meal_dto.total_fat += calc["fat"]
            meal_dto.total_carbs += calc["carb"]

            key = f"bc_{item.barcode}" if item.barcode else f"nm_{item.name}"
            db_product = products_map.get(key)
            product_id: Optional[int] = db_product.id if db_product else None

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
        self, telegram_id: int, item_id: int, new_weight: float
    ) -> MealResponseDTO:
        """
        Update the weight of a meal item.

        Raises:
            AccessDeniedError: item belongs to another user
        """
        user = await self._resolve_user(telegram_id)
        item_ctx = await self._verify_item_ownership(user.id, item_id)

        new_macros: dict[str, float]
        new_macros, deltas = NutritionCalculator.calculate_deltas(item_ctx, new_weight)

        await self.uow.meals.apply_weight_update(
            item_id=item_id,
            meal_id=item_ctx.meal_id,
            new_item_macros=new_macros,
            deltas=deltas,
        )

        meal_orm = await self.uow.meals.get_full_meal(item_ctx.meal_id)
        if not meal_orm:
            raise MealNotFoundError(item_ctx.meal_id)

        return self._map_meal_to_dto(meal_orm)

    async def delete_item(
        self, telegram_id: int, item_id: int
    ) -> Optional[MealResponseDTO]:
        """
        Delete an item from a meal.

        Returns updated MealResponseDTO, or None if the meal became empty.
        Raises AccessDeniedError if the item belongs to another user.
        """
        user = await self._resolve_user(telegram_id)
        item_ctx = await self._verify_item_ownership(user.id, item_id)

        deltas = MacrosDeltaDTO(
            cal=item_ctx.old_cal,
            prot=item_ctx.old_prot,
            fat=item_ctx.old_fat,
            carb=item_ctx.old_carb,
            fiber=item_ctx.old_fiber,
            alcohol=item_ctx.old_alcohol,
        )
        meal_id = item_ctx.meal_id

        await self.uow.meals.remove_item(item_id, meal_id, deltas)

        meal_orm = await self.uow.meals.get_full_meal(meal_id)
        if not meal_orm:
            raise MealNotFoundError(meal_id)

        if not meal_orm.items:
            await self.uow.meals.delete_meal(meal_id)
            return None

        return self._map_meal_to_dto(meal_orm)

    async def save_custom_weight(
        self, telegram_id: int, product_dto: FoodItemDTO, weight: float
    ) -> MealResponseDTO:
        """Save a product with a user-specified weight (used for barcode flow)."""
        user = await self._resolve_user(telegram_id)

        calc: dict[str, float] = NutritionCalculator.calculate_custom_weight(product_dto, weight)

        products_map = await self.uow.products.get_or_create_bulk([product_dto])
        key = (
            f"bc_{product_dto.barcode}"
            if product_dto.barcode
            else f"nm_{product_dto.name}"
        )
        db_product = products_map.get(key)
        product_id: Optional[int] = db_product.id if db_product else None

        meal_dto = MealCreateDTO(
            user_id=user.id,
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
        self, telegram_id: int, item_id: int, new_product_dto: FoodItemDTO
    ) -> MealResponseDTO:
        """
        Replace the product in an existing MealItem (correction after mis-recognition).

        Raises AccessDeniedError if the item belongs to another user.
        """
        user = await self._resolve_user(telegram_id)
        item_ctx = await self._verify_item_ownership(user.id, item_id)

        old_grams = await self.uow.meals.get_item_grams(item_id)

        products_map = await self.uow.products.get_or_create_bulk([new_product_dto])
        key = (
            f"bc_{new_product_dto.barcode}"
            if new_product_dto.barcode
            else f"nm_{new_product_dto.name}"
        )
        db_product = products_map.get(key)
        new_product_id: Optional[int] = db_product.id if db_product else None

        replace_ctx = ItemUpdateContextDTO(
            meal_id=item_ctx.meal_id,
            user_id=user.id,  # Internal ID of the resolved user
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
        calc: dict[str, float]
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
        if not meal_orm:
            raise MealNotFoundError(item_ctx.meal_id)

        return self._map_meal_to_dto(meal_orm)

    async def get_daily_log(self, telegram_id: int) -> list[MealItemResponseDTO]:
        """Return all meal items for the current day in the user's local timezone."""
        user = await self._resolve_user(telegram_id)
        user_tz = self._get_user_timezone(user)

        now_local = datetime.now(user_tz)
        start_utc = datetime.combine(
            now_local.date(), time.min, tzinfo=user_tz
        ).astimezone(ZoneInfo("UTC"))
        end_utc = start_utc + timedelta(days=1)

        items = await self.uow.meals.get_daily_items(user.id, start_utc, end_utc)
        return [self._map_item_to_response(i) for i in items]
