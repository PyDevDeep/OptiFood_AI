"""
app/infrastructure/database/repositories/meal_repository.py — Оновлена версія

Зміни:
1. get_item_and_product_data тепер повертає user_id через JOIN з Meal
   Це дозволяє MealService перевіряти ownership без додаткового запиту
"""

from datetime import datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.infrastructure.database.models import Meal, MealItem, Product
from app.schemas.food import ItemUpdateContextDTO, MacrosDeltaDTO, MealCreateDTO


class MealRepository:
    """
    Ізольований шар доступу до даних (Data Access Layer).
    Ініціалізується через UnitOfWork. Жодних комітів.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_item_and_product_data(
        self, item_id: int
    ) -> ItemUpdateContextDTO | None:
        """
        Завантажує контекст MealItem для оновлення/видалення.

        FIX: Додано JOIN з Meal для отримання user_id.
        Це дозволяє перевіряти ownership в сервісі без додаткового запиту.

        Returns:
            ItemUpdateContextDTO з user_id для IDOR-перевірки, або None якщо item не існує
        """
        stmt = (
            select(MealItem, Product, Meal.user_id)
            .join(Product, MealItem.product_id == Product.id)
            .join(Meal, MealItem.meal_id == Meal.id)  # NEW: JOIN для user_id
            .where(MealItem.id == item_id)
        )
        row = (await self.session.execute(stmt)).first()
        if not row:
            return None

        meal_item, product, user_id = row  # NEW: розпаковуємо user_id
        return ItemUpdateContextDTO(
            meal_id=meal_item.meal_id,
            user_id=user_id,  # NEW: передаємо user_id
            food_name=meal_item.food_name,
            old_cal=meal_item.calculated_calories,
            old_prot=meal_item.calculated_protein,
            old_fat=meal_item.calculated_fat,
            old_carb=meal_item.calculated_carbs,
            old_fiber=getattr(meal_item, "calculated_fiber", 0.0),
            old_alcohol=getattr(meal_item, "calculated_alcohol", 0.0),
            product_cal=product.calories_per_100g,
            product_prot=product.protein_per_100g,
            product_fat=product.fat_per_100g,
            product_carb=product.carbs_per_100g,
            product_fiber=getattr(product, "fiber_per_100g", 0.0),
            product_alcohol=getattr(product, "alcohol_per_100g", 0.0),
        )

    async def apply_weight_update(
        self, item_id: int, meal_id: int, new_item_macros: dict, deltas: MacrosDeltaDTO
    ) -> None:
        await self.session.execute(
            update(MealItem)
            .where(MealItem.id == item_id)
            .values(
                grams=new_item_macros["weight"],
                calculated_calories=new_item_macros["cal"],
                calculated_protein=new_item_macros["prot"],
                calculated_fat=new_item_macros["fat"],
                calculated_carbs=new_item_macros["carb"],
                calculated_fiber=new_item_macros.get("fiber", 0.0),
                calculated_alcohol=new_item_macros.get("alcohol", 0.0),
            )
        )

        await self.session.execute(
            update(Meal)
            .where(Meal.id == meal_id)
            .values(
                total_calories=func.greatest(0.0, Meal.total_calories + deltas.cal),
                total_protein=func.greatest(0.0, Meal.total_protein + deltas.prot),
                total_fat=func.greatest(0.0, Meal.total_fat + deltas.fat),
                total_carbs=func.greatest(0.0, Meal.total_carbs + deltas.carb),
                total_fiber=func.greatest(
                    0.0, getattr(Meal, "total_fiber", 0.0) + deltas.fiber
                ),
                total_alcohol=func.greatest(
                    0.0, getattr(Meal, "total_alcohol", 0.0) + deltas.alcohol
                ),
            )
        )

    async def get_period_totals(
        self, internal_user_id: int, start_utc: datetime, end_utc: datetime
    ) -> dict:
        stmt = (
            select(
                func.sum(Meal.total_calories).label("cal"),
                func.sum(Meal.total_protein).label("prot"),
                func.sum(Meal.total_fat).label("fat"),
                func.sum(Meal.total_carbs).label("carb"),
                func.sum(func.coalesce(getattr(Meal, "total_fiber", 0.0), 0.0)).label(
                    "fiber"
                ),
                func.sum(func.coalesce(getattr(Meal, "total_alcohol", 0.0), 0.0)).label(
                    "alcohol"
                ),
            )
            .where(Meal.user_id == internal_user_id)
            .where(Meal.date >= start_utc)
            .where(Meal.date < end_utc)
        )
        row = (await self.session.execute(stmt)).first()

        if not row or row.cal is None:
            return {"cal": 0, "prot": 0, "fat": 0, "carb": 0, "fiber": 0, "alcohol": 0}

        return {
            "cal": round(row.cal, 1),
            "prot": round(row.prot, 1),
            "fat": round(row.fat, 1),
            "carb": round(row.carb, 1),
            "fiber": round(row.fiber or 0.0, 1),
            "alcohol": round(row.alcohol or 0.0, 1),
        }

    async def create_meal_with_items(self, meal_dto: MealCreateDTO) -> Meal:
        total_fiber = sum(getattr(item, "fiber", 0.0) for item in meal_dto.items)
        total_alcohol = sum(getattr(item, "alcohol", 0.0) for item in meal_dto.items)

        new_meal = Meal(
            user_id=meal_dto.user_id,
            date=datetime.now(timezone.utc),
            total_calories=meal_dto.total_calories,
            total_protein=meal_dto.total_protein,
            total_fat=meal_dto.total_fat,
            total_carbs=meal_dto.total_carbs,
            total_fiber=total_fiber,
            total_alcohol=total_alcohol,
        )
        self.session.add(new_meal)
        await self.session.flush()

        for item in meal_dto.items:
            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=item.product_id,
                food_name=item.name,
                grams=item.grams,
                calculated_calories=item.calories,
                calculated_protein=item.protein,
                calculated_fat=item.fat,
                calculated_carbs=item.carbs,
                calculated_fiber=item.fiber,
                calculated_alcohol=item.alcohol,
            )
            self.session.add(meal_item)

        await self.session.flush()

        created_meal = await self.get_full_meal(new_meal.id)
        if not created_meal:
            # Якщо база підтвердила flush, але не може знайти запис - це інфраструктурний збій
            raise RuntimeError("Internal DB error: Created meal not found")

        return created_meal

    async def get_full_meal(self, meal_id: int) -> Meal | None:
        """
        Завантажує Meal з усіма items.

        FIX: Повертає None замість викидання NoResultFound,
        щоб сервіс міг обробити відсутній meal gracefully.
        """
        stmt = select(Meal).options(selectinload(Meal.items)).where(Meal.id == meal_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def remove_item(
        self, item_id: int, meal_id: int, deltas: MacrosDeltaDTO
    ) -> None:
        await self.session.execute(delete(MealItem).where(MealItem.id == item_id))

        await self.session.execute(
            update(Meal)
            .where(Meal.id == meal_id)
            .values(
                total_calories=func.greatest(0.0, Meal.total_calories - deltas.cal),
                total_protein=func.greatest(0.0, Meal.total_protein - deltas.prot),
                total_fat=func.greatest(0.0, Meal.total_fat - deltas.fat),
                total_carbs=func.greatest(0.0, Meal.total_carbs - deltas.carb),
                total_fiber=func.greatest(
                    0.0, getattr(Meal, "total_fiber", 0.0) - deltas.fiber
                ),
                total_alcohol=func.greatest(
                    0.0, getattr(Meal, "total_alcohol", 0.0) - deltas.alcohol
                ),
            )
        )

    async def delete_meal(self, meal_id: int) -> None:
        await self.session.execute(delete(Meal).where(Meal.id == meal_id))

    async def get_item_grams(self, item_id: int) -> float:
        stmt = select(MealItem.grams).where(MealItem.id == item_id)
        result = (await self.session.execute(stmt)).scalar_one_or_none()
        return result or 100.0

    async def replace_item_product(
        self,
        item_id: int,
        new_product_id: int | None,
        new_food_name: str,
        new_macros: dict,
        deltas: MacrosDeltaDTO,
        meal_id: int,
    ) -> None:
        await self.session.execute(
            update(MealItem)
            .where(MealItem.id == item_id)
            .values(
                product_id=new_product_id,
                food_name=new_food_name,
                grams=new_macros["weight"],
                calculated_calories=new_macros["cal"],
                calculated_protein=new_macros["prot"],
                calculated_fat=new_macros["fat"],
                calculated_carbs=new_macros["carb"],
                calculated_fiber=new_macros.get("fiber", 0.0),
                calculated_alcohol=new_macros.get("alcohol", 0.0),
            )
        )

        await self.session.execute(
            update(Meal)
            .where(Meal.id == meal_id)
            .values(
                total_calories=func.greatest(0.0, Meal.total_calories + deltas.cal),
                total_protein=func.greatest(0.0, Meal.total_protein + deltas.prot),
                total_fat=func.greatest(0.0, Meal.total_fat + deltas.fat),
                total_carbs=func.greatest(0.0, Meal.total_carbs + deltas.carb),
                total_fiber=func.greatest(
                    0.0, getattr(Meal, "total_fiber", 0.0) + deltas.fiber
                ),
                total_alcohol=func.greatest(
                    0.0, getattr(Meal, "total_alcohol", 0.0) + deltas.alcohol
                ),
            )
        )

    async def get_daily_items(
        self, internal_user_id: int, start_utc: datetime, end_utc: datetime
    ) -> list[MealItem]:
        """Витягує всі записи продуктів за вказаний проміжок часу для дашборду."""
        stmt = (
            select(MealItem)
            .join(Meal, MealItem.meal_id == Meal.id)
            .where(Meal.user_id == internal_user_id)
            .where(Meal.date >= start_utc)
            .where(Meal.date < end_utc)
            .order_by(Meal.date.asc(), MealItem.id.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def count_active_days(
        self, internal_user_id: int, start_utc: datetime, end_utc: datetime
    ) -> int:
        """Повертає кількість унікальних дат, коли користувач мав записи їжі."""
        stmt = (
            select(func.count(func.distinct(func.date(Meal.date))))
            .where(Meal.user_id == internal_user_id)
            .where(Meal.date >= start_utc)
            .where(Meal.date < end_utc)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0
