from datetime import date

from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import Meal, MealItem, Product, User
from app.schemas.food import FoodItemDTO, MealItemResponseDTO, MealResponseDTO


class MealRepository:
    """
    Ізольований шар доступу до даних (Data Access Layer).
    Ініціалізується через UnitOfWork. Жодних комітів.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_user_by_tg_id(self, telegram_id: int) -> User | None:
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        return (await self.session.execute(user_stmt)).scalar_one_or_none()

    async def get_item_and_product_data(self, item_id: int) -> dict | None:
        stmt = (
            select(MealItem, Product)
            .join(Product, MealItem.product_id == Product.id)
            .where(MealItem.id == item_id)
        )
        row = (await self.session.execute(stmt)).first()
        if not row:
            return None

        meal_item, product = row
        return {
            "meal_id": meal_item.meal_id,
            "food_name": meal_item.food_name,
            "old_cal": meal_item.calculated_calories,
            "old_prot": meal_item.calculated_protein,
            "old_fat": meal_item.calculated_fat,
            "old_carb": meal_item.calculated_carbs,
            "product_cal": product.calories_per_100g,
            "product_prot": product.protein_per_100g,
            "product_fat": product.fat_per_100g,
            "product_carb": product.carbs_per_100g,
        }

    async def apply_weight_update(
        self, item_id: int, meal_id: int, new_item_macros: dict, deltas: dict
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
            )
        )

        await self.session.execute(
            update(Meal)
            .where(Meal.id == meal_id)
            .values(
                total_calories=Meal.total_calories + deltas["cal"],
                total_protein=Meal.total_protein + deltas["prot"],
                total_fat=Meal.total_fat + deltas["fat"],
                total_carbs=Meal.total_carbs + deltas["carb"],
            )
        )

    async def get_daily_totals(self, internal_user_id: int, target_date: date) -> dict:
        """Агрегує макроси за конкретний день. Виключно SQL-логіка, без бізнес-правил."""
        stmt = (
            select(
                func.sum(Meal.total_calories).label("cal"),
                func.sum(Meal.total_protein).label("prot"),
                func.sum(Meal.total_fat).label("fat"),
                func.sum(Meal.total_carbs).label("carb"),
            )
            .where(Meal.user_id == internal_user_id)
            # Припущення: у моделі Meal є поле created_at
            .where(func.date(Meal.date) == target_date)
        )
        row = (await self.session.execute(stmt)).first()

        if not row or row.cal is None:
            return {"cal": 0, "prot": 0, "fat": 0, "carb": 0}

        return {
            "cal": round(row.cal, 1),
            "prot": round(row.prot, 1),
            "fat": round(row.fat, 1),
            "carb": round(row.carb, 1),
        }

    async def create_meal_with_items(
        self, user_id: int, meal_totals: dict, items_data: list[dict]
    ) -> MealResponseDTO:
        """Тільки CRUD. Ніяких підрахунків чи створення Product тут."""
        new_meal = Meal(
            user_id=user_id,  # Виправлено F821: використовуємо аргумент user_id
            total_calories=meal_totals["cal"],
            total_protein=meal_totals["prot"],
            total_fat=meal_totals["fat"],
            total_carbs=meal_totals["carb"],
        )
        self.session.add(new_meal)
        await self.session.flush()

        for item in items_data:
            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=item["product_id"],
                food_name=item["name"],
                grams=item["weight"],
                calculated_calories=item["cal"],
                calculated_protein=item["prot"],
                calculated_fat=item["fat"],
                calculated_carbs=item["carb"],
            )
            self.session.add(meal_item)

        await self.session.flush()

        # Виправлено reportReturnType: повертаємо словник, а не об'єкт Meal
        return await self.get_full_meal(new_meal.id)

    async def get_full_meal(self, meal_id: int) -> MealResponseDTO:
        """Повертає повну структуру прийому їжі у вигляді строгого DTO."""
        stmt = select(Meal).where(Meal.id == meal_id)
        meal = (await self.session.execute(stmt)).scalar_one()

        stmt_items = (
            select(MealItem).where(MealItem.meal_id == meal_id).order_by(MealItem.id)
        )
        items = (await self.session.execute(stmt_items)).scalars().all()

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
                for i in items
            ],
        )
