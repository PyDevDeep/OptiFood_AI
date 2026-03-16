from datetime import date

from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DomainError
from app.infrastructure.database.models import Meal, MealItem, Product, User
from app.schemas.food import FoodItemDTO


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

    # ЗМІНЕНО: Прибрано pg_trgm (similarity). Тільки точний пошук.
    async def find_product_by_name(self, food_name: str) -> Product | None:
        """Швидкий пошук за точним збігом назви."""
        stmt = select(Product).where(Product.name == food_name).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_real_product_by_barcode(self, barcode: str) -> Product | None:
        """L0 Кеш: Миттєвий пошук продукту за штрихкодом у локальній базі."""
        stmt = select(Product).where(Product.barcode == barcode).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    # ДОДАНО: Для отримання продукту після Rapidfuzz
    async def get_product_by_id(self, product_id: int) -> Product | None:
        """Миттєвий пошук за первинним ключем."""
        return await self.session.get(Product, product_id)

    async def save_calculated_items(
        self, telegram_id: int, items_data: list[tuple[FoodItemDTO, dict]]
    ) -> dict:
        db_user = await self.get_user_by_tg_id(telegram_id)
        if not db_user:
            raise DomainError("user_not_found")

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=sum(macros["cal"] for _, macros in items_data),
            total_protein=sum(macros["prot"] for _, macros in items_data),
            total_fat=sum(macros["fat"] for _, macros in items_data),
            total_carbs=sum(macros["carb"] for _, macros in items_data),
        )
        self.session.add(new_meal)
        await self.session.flush()

        barcodes_to_search = {dto.barcode for dto, _ in items_data if dto.barcode}
        names_to_search = {dto.name for dto, _ in items_data}

        existing_products = {}
        if barcodes_to_search or names_to_search:
            conditions = []
            if barcodes_to_search:
                conditions.append(Product.barcode.in_(barcodes_to_search))
            if names_to_search:
                conditions.append(Product.name.in_(names_to_search))

            prod_stmt = select(Product).where(or_(*conditions))
            for prod in (await self.session.execute(prod_stmt)).scalars().all():
                if prod.barcode:
                    existing_products[f"bc_{prod.barcode}"] = prod
                existing_products[f"nm_{prod.name}"] = prod

        added_items = []
        for dto, macros in items_data:
            db_product = existing_products.get(
                f"bc_{dto.barcode}"
            ) or existing_products.get(f"nm_{dto.name}")

            if not db_product:
                db_product = Product(
                    name=dto.name,
                    brand=dto.brand or "AI",
                    barcode=dto.barcode,
                    calories_per_100g=dto.calories_per_100g,
                    protein_per_100g=dto.protein_per_100g,
                    fat_per_100g=dto.fat_per_100g,
                    carbs_per_100g=dto.carbs_per_100g,
                    source=dto.source,
                    default_weight=dto.grams_per_unit,
                    confidence_score=1.0,
                )
                self.session.add(db_product)
                await self.session.flush()
                existing_products[f"nm_{dto.name}"] = db_product

            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=db_product.id,
                food_name=db_product.name,
                grams=macros["weight"],
                calculated_calories=macros["cal"],
                calculated_protein=macros["prot"],
                calculated_fat=macros["fat"],
                calculated_carbs=macros["carb"],
            )
            self.session.add(meal_item)
            await self.session.flush()

            added_items.append(
                {
                    "id": meal_item.id,
                    "name": meal_item.food_name,
                    "weight": macros["weight"],
                    "cal": macros["cal"],
                    "prot": macros["prot"],
                    "fat": macros["fat"],
                    "carb": macros["carb"],
                }
            )
        await self.session.flush()

        return await self.get_full_meal_dict(new_meal.id)

    async def save_custom_weight_meal(
        self, telegram_id: int, product: FoodItemDTO, calc: dict
    ) -> dict:
        db_user = await self.get_user_by_tg_id(telegram_id)
        if not db_user:
            raise DomainError("user_not_found")

        conditions = [Product.name == product.name]
        if product.barcode:
            conditions.append(Product.barcode == product.barcode)

        stmt = select(Product).where(or_(*conditions)).limit(1)
        db_product = (await self.session.execute(stmt)).scalar_one_or_none()

        if not db_product:
            db_product = Product(
                name=product.name,
                brand=product.brand or "Unknown",
                barcode=product.barcode,
                calories_per_100g=product.calories_per_100g,
                protein_per_100g=product.protein_per_100g,
                fat_per_100g=product.fat_per_100g,
                carbs_per_100g=product.carbs_per_100g,
                source=product.source,
                default_weight=product.grams_per_unit,
                confidence_score=1.0,
            )
            self.session.add(db_product)
            await self.session.flush()

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=calc["cal"],
            total_protein=calc["prot"],
            total_fat=calc["fat"],
            total_carbs=calc["carb"],
        )
        self.session.add(new_meal)
        await self.session.flush()

        meal_item = MealItem(
            meal_id=new_meal.id,
            product_id=db_product.id,
            food_name=db_product.name,
            grams=calc["weight"],
            calculated_calories=calc["cal"],
            calculated_protein=calc["prot"],
            calculated_fat=calc["fat"],
            calculated_carbs=calc["carb"],
        )
        self.session.add(meal_item)

        await self.session.flush()

        return await self.get_full_meal_dict(new_meal.id)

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
        self, user_id: int, meal_data: dict, items_data: list[dict]
    ) -> Meal:
        """Тільки CRUD. Ніяких підрахунків чи створення Product тут."""
        new_meal = Meal(
            user_id=user_id,
            total_calories=meal_data["cal"],
            total_protein=meal_data["prot"],
            total_fat=meal_data["fat"],
            total_carbs=meal_data["carb"],
        )
        self.session.add(new_meal)
        await self.session.flush()

        for item in items_data:
            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=item.get("product_id"),
                food_name=item["name"],
                grams=item["weight"],
                calculated_calories=item["cal"],
                calculated_protein=item["prot"],
                calculated_fat=item["fat"],
                calculated_carbs=item["carb"],
            )
            self.session.add(meal_item)

        await self.session.flush()
        return new_meal

    async def get_top_products_for_cache(
        self, limit: int = 10000
    ) -> list[tuple[int, str]]:
        """
        Витягує Топ-N найпопулярніших продуктів для In-Memory словника.
        Популярність визначається кількістю записів у таблиці meal_items.
        """
        stmt = (
            select(Product.id, Product.name)
            .outerjoin(
                MealItem, Product.id == MealItem.product_id
            )  # Джойнимо історію їжі
            .group_by(Product.id, Product.name)  # Групуємо по продукту
            .order_by(
                desc(func.count(MealItem.id))
            )  # Сортуємо від найчастіших до найрідкісніших
            .limit(limit)
        )

        result = await self.session.execute(stmt)
        return [(row.id, row.name) for row in result.all()]

    async def get_full_meal_dict(self, meal_id: int) -> dict:
        """Повертає повну структуру прийому їжі для рендеру картки UI."""
        stmt = select(Meal).where(Meal.id == meal_id)
        meal = (await self.session.execute(stmt)).scalar_one()

        stmt_items = (
            select(MealItem).where(MealItem.meal_id == meal_id).order_by(MealItem.id)
        )
        items = (await self.session.execute(stmt_items)).scalars().all()

        return {
            "meal_id": meal.id,
            "total_calories": round(meal.total_calories, 1),
            "total_protein": round(meal.total_protein, 1),
            "total_fat": round(meal.total_fat, 1),
            "total_carbs": round(meal.total_carbs, 1),
            "items": [
                {
                    "id": i.id,
                    "name": i.food_name,
                    "weight": i.grams,
                    "cal": i.calculated_calories,
                    "prot": i.calculated_protein,
                    "fat": i.calculated_fat,
                    "carb": i.calculated_carbs,
                }
                for i in items
            ],
        }
