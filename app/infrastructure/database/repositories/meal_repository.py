from datetime import date

from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import DomainError
from app.infrastructure.database.models import Meal, MealItem, Product, User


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

    async def find_product_by_name(self, food_name: str) -> Product | None:
        similarity_threshold = settings.FUZZY_SEARCH_THRESHOLD
        stmt = (
            select(Product)
            .where(func.similarity(Product.name, food_name) > similarity_threshold)
            .order_by(desc(func.similarity(Product.name, food_name)))
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def save_calculated_items(
        self, telegram_id: int, calculated_items: list
    ) -> dict:
        db_user = await self.get_user_by_tg_id(telegram_id)
        if not db_user:
            raise DomainError("user_not_found")

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=sum(item["cal"] for item in calculated_items),
            total_protein=sum(item["prot"] for item in calculated_items),
            total_fat=sum(item["fat"] for item in calculated_items),
            total_carbs=sum(item["carb"] for item in calculated_items),
        )
        self.session.add(new_meal)
        await self.session.flush()

        barcodes_to_search = {
            str(i["barcode"]).strip() for i in calculated_items if i.get("barcode")
        }
        names_to_search = {i["name"] for i in calculated_items if i.get("name")}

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
        for item in calculated_items:
            barcode = str(item.get("barcode", "")).strip()
            food_name = item.get("name", "Невідомо")

            db_product = existing_products.get(
                f"bc_{barcode}"
            ) or existing_products.get(f"nm_{food_name}")

            if not db_product:
                db_product = Product(
                    name=food_name,
                    brand=item.get("brand", "AI"),
                    barcode=barcode,
                    calories_per_100g=item.get("calories_per_100g", 0),
                    protein_per_100g=item.get("protein_per_100g", 0),
                    fat_per_100g=item.get("fat_per_100g", 0),
                    carbs_per_100g=item.get("carbs_per_100g", 0),
                    source=item.get("source", "ai"),
                    default_weight=100.0,
                    confidence_score=1.0,
                )
                self.session.add(db_product)
                await self.session.flush()
                existing_products[f"nm_{food_name}"] = db_product

            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=db_product.id,
                food_name=db_product.name,
                grams=item["weight"],
                calculated_calories=item["cal"],
                calculated_protein=item["prot"],
                calculated_fat=item["fat"],
                calculated_carbs=item["carb"],
            )
            self.session.add(meal_item)
            await self.session.flush()

            added_items.append(
                {
                    "id": meal_item.id,
                    "name": meal_item.food_name,
                    "weight": item["weight"],
                    "cal": item["cal"],
                    "prot": item["prot"],
                    "fat": item["fat"],
                    "carb": item["carb"],
                }
            )

        # Повертаємо чистий DTO без сміттєвого "status": "success"
        return {
            "meal_id": new_meal.id,
            "total_calories": round(new_meal.total_calories, 1),
            "items": added_items,
        }

    async def save_custom_weight_meal(
        self, telegram_id: int, product: dict, calc: dict
    ) -> dict:
        db_user = await self.get_user_by_tg_id(telegram_id)
        if not db_user:
            raise DomainError("user_not_found")

        raw_barcode = product.get("barcode")
        barcode = str(raw_barcode).strip() if raw_barcode else ""

        conditions = [Product.name == product["name"]]
        if barcode:
            conditions.append(Product.barcode == barcode)

        stmt = select(Product).where(or_(*conditions)).limit(1)
        db_product = (await self.session.execute(stmt)).scalar_one_or_none()

        if not db_product:
            db_product = Product(
                name=product["name"],
                brand=product.get("brand", "Unknown"),
                barcode=barcode,
                calories_per_100g=product["calories_per_100g"],
                protein_per_100g=product["protein_per_100g"],
                fat_per_100g=product["fat_per_100g"],
                carbs_per_100g=product["carbs_per_100g"],
                source=product.get("source", "barcode_api"),
                default_weight=100.0,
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

        return {"product_name": product["name"], **calc}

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
