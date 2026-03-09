from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.infrastructure.database.models import Meal, MealItem, Product, User


class MealRepository:
    """
    Ізольований шар доступу до даних (Data Access Layer) для роботи зі щоденником харчування.
    Тут виконуються всі прямі SQL-запити.
    """

    @staticmethod
    async def get_user_by_tg_id(telegram_id: int, session: AsyncSession) -> User | None:
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        return (await session.execute(user_stmt)).scalar_one_or_none()

    @staticmethod
    async def find_product_by_name(
        food_name: str, session: AsyncSession
    ) -> Product | None:
        """Level 2 AI Pipeline: Локальний пошук у БД через Fuzzy Search (pg_trgm)."""
        similarity_threshold = settings.FUZZY_SEARCH_THRESHOLD

        stmt = (
            select(Product)
            .where(func.similarity(Product.name, food_name) > similarity_threshold)
            .order_by(desc(func.similarity(Product.name, food_name)))
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def save_calculated_items(
        telegram_id: int, calculated_items: list, session: AsyncSession
    ) -> dict:
        db_user = await MealRepository.get_user_by_tg_id(telegram_id, session)
        if not db_user:
            return {"status": "error", "message": "user_not_found"}

        # Сумуємо вже розраховані значення
        new_meal = Meal(
            user_id=db_user.id,
            total_calories=sum(item["cal"] for item in calculated_items),
            total_protein=sum(item["prot"] for item in calculated_items),
            total_fat=sum(item["fat"] for item in calculated_items),
            total_carbs=sum(item["carb"] for item in calculated_items),
        )
        session.add(new_meal)
        await session.flush()

        barcodes_to_search = {
            str(i["barcode"]).strip() for i in calculated_items if i.get("barcode")
        }
        names_to_search = {i["name"] for i in calculated_items if i.get("name")}

        existing_products = {}
        if barcodes_to_search or names_to_search:
            from sqlalchemy import or_

            conditions = []
            if barcodes_to_search:
                conditions.append(Product.barcode.in_(barcodes_to_search))
            if names_to_search:
                conditions.append(Product.name.in_(names_to_search))

            prod_stmt = select(Product).where(or_(*conditions))
            for prod in (await session.execute(prod_stmt)).scalars().all():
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
                session.add(db_product)
                await session.flush()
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
            session.add(meal_item)
            await session.flush()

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

        await session.commit()
        return {
            "status": "success",
            "meal_id": new_meal.id,
            "total_calories": round(new_meal.total_calories, 1),
            "items": added_items,
        }

    @staticmethod
    async def save_custom_weight_meal(
        telegram_id: int, product: dict, calc: dict, session: AsyncSession
    ) -> dict:
        db_user = await MealRepository.get_user_by_tg_id(telegram_id, session)
        if not db_user:
            return {"status": "error", "message": "user_not_found"}

        raw_barcode = product.get("barcode")
        barcode = str(raw_barcode).strip() if raw_barcode else ""
        db_product = None

        conditions = [Product.name == product["name"]]
        if barcode:
            conditions.append(Product.barcode == barcode)

        stmt = select(Product).where(or_(*conditions)).limit(1)
        db_product = (await session.execute(stmt)).scalar_one_or_none()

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
            session.add(db_product)
            await session.flush()

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=calc["cal"],
            total_protein=calc["prot"],
            total_fat=calc["fat"],
            total_carbs=calc["carb"],
        )
        session.add(new_meal)
        await session.flush()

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
        session.add(meal_item)
        await session.commit()

        return {"status": "success", "product_name": product["name"], **calc}

    @staticmethod
    async def get_item_and_product_data(
        item_id: int, session: AsyncSession
    ) -> dict | None:
        """Повертає сирий словник (DTO), ховаючи ORM від сервісу. Жодних блокувань."""
        stmt = (
            select(MealItem, Product)
            .join(Product, MealItem.product_id == Product.id)
            .where(MealItem.id == item_id)
        )
        row = (await session.execute(stmt)).first()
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

    @staticmethod
    async def apply_weight_update(
        item_id: int,
        meal_id: int,
        new_item_macros: dict,
        deltas: dict,
        session: AsyncSession,
    ) -> None:
        """Атомарно оновлює БД на рівні SQL. Блокування (Pessimistic Locking) більше не потрібне."""

        # 1. Оновлюємо сам ітем
        await session.execute(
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

        # 2. Атомарно оновлюємо сумарні макроси прийому їжі (SQL: SET total = total + delta)
        await session.execute(
            update(Meal)
            .where(Meal.id == meal_id)
            .values(
                total_calories=Meal.total_calories + deltas["cal"],
                total_protein=Meal.total_protein + deltas["prot"],
                total_fat=Meal.total_fat + deltas["fat"],
                total_carbs=Meal.total_carbs + deltas["carb"],
            )
        )

        # Репозиторій сам керує фіксацією своєї транзакції
        await session.commit()
