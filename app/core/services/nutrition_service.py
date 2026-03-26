"""
MealService — Refactored Version

Зміни відносно оригіналу:
1. SRP: Уніфікований API на telegram_id (хендлери не знають про internal ID)
2. DRY: Витягнуто _resolve_user, _map_item_to_response, _get_user_timezone
3. IDOR Fix: Додано _verify_item_ownership для перевірки власності
4. Видалено мертві параметри user_id там, де вони не використовувались

Міграційний шлях:
- Хендлери замінюють user.id → user.telegram_id
- Воркер-таски теж переходять на telegram_id
- Backward compatibility: можна тимчасово залишити старі сигнатури з @deprecated
"""

from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING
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

# Примітка: ItemUpdateContextDTO тепер містить user_id для IDOR-перевірки


class MealService:
    """
    Application Service для управління прийомами їжі.

    Принципи:
    - Публічний API приймає лише telegram_id (інкапсуляція internal ID)
    - Кожна операція з item перевіряє ownership (IDOR захист)
    - Єдина відповідальність: оркестрація транзакцій, делегування до Calculator
    """

    def __init__(self, uow: IUnitOfWork):
        self.uow = uow

    # ==========================================
    # PRIVATE: Резолвинг та валідація (DRY)
    # ==========================================

    async def _resolve_user(self, telegram_id: int) -> "UserModel":
        """
        Резолвить telegram_id → UserModel.

        Єдина точка резолвингу в сервісі — DRY.
        Викидає DomainError якщо користувач не існує.
        """
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise UserNotFoundError(telegram_id)
        return user

    async def _verify_item_ownership(
        self, user_internal_id: int, item_id: int
    ) -> ItemUpdateContextDTO:
        """
        Завантажує ItemUpdateContextDTO та перевіряє ownership.

        IDOR Protection: якщо item не належить користувачу — access_denied.

        Оптимізація: user_id тепер повертається разом з ItemUpdateContextDTO
        через JOIN в репозиторії, тому додатковий запит get_full_meal не потрібен.
        """
        item_ctx = await self.uow.meals.get_item_and_product_data(item_id)
        if not item_ctx:
            raise ItemNotFoundError(item_id)

        if item_ctx.user_id != user_internal_id:
            raise AccessDeniedError()

        return item_ctx

    def _get_user_timezone(self, user: "UserModel") -> ZoneInfo:
        """Безпечно отримує timezone користувача з fallback на UTC."""
        tz_str = getattr(user, "timezone", "UTC") or "UTC"
        try:
            return ZoneInfo(tz_str)
        except (KeyError, ZoneInfoNotFoundError):
            return ZoneInfo("UTC")

    # ==========================================
    # PRIVATE: Маппінг (DRY)
    # ==========================================

    @staticmethod
    def _map_item_to_response(item: "MealItem") -> MealItemResponseDTO:
        """Єдиний маппер MealItem ORM → DTO. Використовується скрізь."""
        return MealItemResponseDTO(
            id=item.id,
            name=item.food_name,
            weight=item.grams,
            cal=item.calculated_calories,
            prot=item.calculated_protein,
            fat=item.calculated_fat,
            carb=item.calculated_carbs,
            fiber=round(getattr(item, "calculated_fiber", 0.0), 1),
            alcohol=round(getattr(item, "calculated_alcohol", 0.0), 1),
        )

    @classmethod
    def _map_meal_to_dto(cls, meal: "Meal") -> MealResponseDTO:
        """Маппер Meal ORM → DTO з використанням _map_item_to_response."""
        return MealResponseDTO(
            meal_id=meal.id,
            total_calories=round(meal.total_calories, 1),
            total_protein=round(meal.total_protein, 1),
            total_fat=round(meal.total_fat, 1),
            total_carbs=round(meal.total_carbs, 1),
            items=[cls._map_item_to_response(i) for i in meal.items],
        )

    # ==========================================
    # PUBLIC API: Всі методи приймають telegram_id
    # ==========================================

    async def get_meal(self, telegram_id: int, meal_id: int) -> MealResponseDTO:
        """
        Отримує прийом їжі за ID з перевіркою ownership.

        Args:
            telegram_id: Публічний ідентифікатор користувача Telegram
            meal_id: ID прийому їжі

        Raises:
            DomainError("user_not_found"): Користувач не існує
            DomainError("meal_not_found"): Прийом їжі не існує
            DomainError("access_denied"): Прийом їжі належить іншому користувачу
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
        """
        Обробляє та зберігає новий прийом їжі.

        Args:
            telegram_id: Публічний ідентифікатор користувача
            raw_items: Список розпізнаних продуктів
        """
        user = await self._resolve_user(telegram_id)

        products_map = await self.uow.products.get_or_create_bulk(raw_items)

        meal_dto = MealCreateDTO(
            user_id=user.id,  # Internal ID використовується лише тут, всередині сервісу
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
        self, telegram_id: int, item_id: int, new_weight: float
    ) -> MealResponseDTO:
        """
        Оновлює вагу продукту в прийомі їжі.

        Args:
            telegram_id: Публічний ідентифікатор користувача
            item_id: ID продукту для оновлення
            new_weight: Нова вага в грамах

        Raises:
            DomainError("access_denied"): Продукт належить іншому користувачу
        """
        user = await self._resolve_user(telegram_id)
        item_ctx = await self._verify_item_ownership(user.id, item_id)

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
    ) -> MealResponseDTO | None:
        """
        Видаляє продукт з прийому їжі.

        Args:
            telegram_id: Публічний ідентифікатор користувача
            item_id: ID продукту для видалення

        Returns:
            MealResponseDTO з оновленими даними, або None якщо прийом їжі став порожнім

        Raises:
            DomainError("access_denied"): Продукт належить іншому користувачу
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
        """
        Зберігає продукт з кастомною вагою (для штрихкодів).

        Args:
            telegram_id: Публічний ідентифікатор користувача
            product_dto: DTO продукту
            weight: Кастомна вага в грамах
        """
        user = await self._resolve_user(telegram_id)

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
        Замінює продукт у існуючому MealItem (виправлення помилки розпізнавання).

        Args:
            telegram_id: Публічний ідентифікатор користувача
            item_id: ID продукту для заміни
            new_product_dto: DTO нового продукту

        Raises:
            DomainError("access_denied"): Продукт належить іншому користувачу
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
        new_product_id = db_product.id if db_product else None

        replace_ctx = ItemUpdateContextDTO(
            meal_id=item_ctx.meal_id,
            user_id=user.id,  # <--- ДОДАНО. Використовуємо internal ID резолвнутого юзера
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
        if not meal_orm:
            raise MealNotFoundError(item_ctx.meal_id)

        return self._map_meal_to_dto(meal_orm)

    async def get_daily_log(self, telegram_id: int) -> list[MealItemResponseDTO]:
        """
        Отримує всі записи за поточний день користувача.

        Args:
            telegram_id: Публічний ідентифікатор користувача

        Returns:
            Список MealItemResponseDTO за сьогодні (в timezone користувача)
        """
        user = await self._resolve_user(telegram_id)
        user_tz = self._get_user_timezone(user)

        now_local = datetime.now(user_tz)
        start_utc = datetime.combine(
            now_local.date(), time.min, tzinfo=user_tz
        ).astimezone(ZoneInfo("UTC"))
        end_utc = start_utc + timedelta(days=1)

        items = await self.uow.meals.get_daily_items(user.id, start_utc, end_utc)
        return [self._map_item_to_response(i) for i in items]
