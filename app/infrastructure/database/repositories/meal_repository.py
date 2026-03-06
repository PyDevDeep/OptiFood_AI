from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import Meal, MealItem, Product, User


class MealRepository:
    """
    Ізольований шар доступу до даних (Data Access Layer).
    Відповідає за SQL-запити та фізичне збереження даних у PostgreSQL.
    """

    @staticmethod
    async def get_user_by_tg_id(telegram_id: int, session: AsyncSession) -> User | None:
        """Пошук користувача за його Telegram ID[cite: 214]."""
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        return (await session.execute(user_stmt)).scalar_one_or_none()

    @staticmethod
    async def find_product_by_name(
        food_name: str, session: AsyncSession
    ) -> Product | None:
        """
        Level 2 AI Pipeline: Локальний пошук у БД через Fuzzy Search (pg_trgm)[cite: 214, 215].
        Шукає продукти з відсотком збігу понад 20%[cite: 216, 217].
        """
        similarity_threshold = 0.2

        stmt = (
            select(Product)
            .where(func.similarity(Product.name, food_name) > similarity_threshold)
            .order_by(desc(func.similarity(Product.name, food_name)))
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def save_parsed_items(
        telegram_id: int, items: list, session: AsyncSession
    ) -> dict:
        """
        Зберігає список розпізнаних продуктів у новий прийом їжі[cite: 217, 218].
        Розрахунок макросів базується на даних, переданих з Orchestrator.
        """
        db_user = await MealRepository.get_user_by_tg_id(telegram_id, session)
        if not db_user:
            return {"status": "error", "message": "user_not_found"}

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=0.0,
            total_protein=0.0,
            total_fat=0.0,
            total_carbs=0.0,
        )
        session.add(new_meal)
        await session.flush()

        added_items = []
        for item in items:
            if not isinstance(item, dict):
                continue

            # Розрахунок ваги: пріоритет у вже розрахованої ваги з Orchestrator
            weight = item.get("weight") or round(
                float(item["amount"]) * float(item.get("grams_per_unit", 1.0)), 1
            )
            multiplier = weight / 100.0

            # Обчислення макросів для конкретної порції
            cal = round(item.get("calories_per_100g", 0) * multiplier, 1)
            prot = round(item.get("protein_per_100g", 0) * multiplier, 1)
            fat = round(item.get("fat_per_100g", 0) * multiplier, 1)
            carb = round(item.get("carbs_per_100g", 0) * multiplier, 1)

            # Пошук існуючого продукту або створення нового
            barcode = str(item.get("barcode", "")).strip()
            db_product = None

            if barcode:
                prod_stmt = select(Product).where(Product.barcode == barcode).limit(1)
                db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

            if not db_product:
                food_name = item.get("name", "Невідомо")
                name_stmt = select(Product).where(Product.name == food_name).limit(1)
                db_product = (await session.execute(name_stmt)).scalar_one_or_none()

            if not db_product:
                db_product = Product(
                    name=item.get("name", "Невідомо"),
                    brand=item.get("brand", "AI"),
                    barcode=barcode,
                    calories_per_100g=item.get("calories_per_100g", 0),
                    protein_per_100g=item.get("protein_per_100g", 0),
                    fat_per_100g=item.get("fat_per_100g", 0),
                    carbs_per_100g=item.get("carbs_per_100g", 0),
                    source=item.get("source", "ai"),
                )
                session.add(db_product)
                await session.flush()

            # Створення запису про конкретний ітем у прийомі їжі
            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=db_product.id,
                food_name=db_product.name,
                grams=weight,
                calculated_calories=cal,
                calculated_protein=prot,
                calculated_fat=fat,
                calculated_carbs=carb,
            )
            session.add(meal_item)

            # Агрегація макросів у прийомі їжі
            new_meal.total_calories += cal
            new_meal.total_protein += prot
            new_meal.total_fat += fat
            new_meal.total_carbs += carb

            added_items.append(
                {
                    "id": meal_item.id,
                    "name": meal_item.food_name,
                    "weight": weight,
                    "cal": cal,
                    "prot": prot,
                    "fat": fat,
                    "carb": carb,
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
        telegram_id: int, product: dict, weight: float, session: AsyncSession
    ) -> dict:
        """Збереження продукту з ручним введенням ваги (наприклад, після вибору з кнопок)[cite: 232]."""
        db_user = await MealRepository.get_user_by_tg_id(telegram_id, session)
        if not db_user:
            return {"status": "error", "message": "user_not_found"}

        multiplier = weight / 100.0
        cal_portion = round(product["calories_per_100g"] * multiplier, 1)
        prot_portion = round(product["protein_per_100g"] * multiplier, 1)
        fat_portion = round(product["fat_per_100g"] * multiplier, 1)
        carb_portion = round(product["carbs_per_100g"] * multiplier, 1)

        # Логіка ідентифікації продукту
        barcode = str(product.get("barcode", "")).strip()
        db_product = None

        if barcode:
            stmt = select(Product).where(Product.barcode == barcode).limit(1)
            db_product = (await session.execute(stmt)).scalar_one_or_none()

        if not db_product:
            stmt = select(Product).where(Product.name == product["name"]).limit(1)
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
                source=product.get("source", "manual"),
            )
            session.add(db_product)
            await session.flush()

        new_meal = Meal(
            user_id=db_user.id,
            total_calories=cal_portion,
            total_protein=prot_portion,
            total_fat=fat_portion,
            total_carbs=carb_portion,
        )
        session.add(new_meal)
        await session.flush()

        meal_item = MealItem(
            meal_id=new_meal.id,
            product_id=db_product.id,
            food_name=db_product.name,
            grams=weight,
            calculated_calories=cal_portion,
            calculated_protein=prot_portion,
            calculated_fat=fat_portion,
            calculated_carbs=carb_portion,
        )
        session.add(meal_item)
        await session.commit()

        return {
            "status": "success",
            "product_name": product["name"],
            "weight": weight,
            "cal": cal_portion,
            "prot": prot_portion,
            "fat": fat_portion,
            "carb": carb_portion,
        }

    @staticmethod
    async def update_item_weight(
        item_id: int, new_weight: float, session: AsyncSession
    ) -> dict:
        """Оновлення ваги вже існуючого ітема з перерахунком макросів прийому їжі[cite: 240]."""
        item_stmt = select(MealItem).where(MealItem.id == item_id)
        meal_item = (await session.execute(item_stmt)).scalar_one_or_none()
        if not meal_item:
            return {"status": "error", "message": "item_not_found"}

        prod_stmt = select(Product).where(Product.id == meal_item.product_id)
        db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

        meal_stmt = select(Meal).where(Meal.id == meal_item.meal_id)
        meal = (await session.execute(meal_stmt)).scalar_one_or_none()

        if not db_product or not meal:
            return {"status": "error", "message": "data_integrity_error"}

        # Віднімаємо старі значення
        meal.total_calories -= meal_item.calculated_calories
        meal.total_protein -= meal_item.calculated_protein
        meal.total_fat -= meal_item.calculated_fat
        meal.total_carbs -= meal_item.calculated_carbs

        # Рахуємо нові значення на основі нової ваги
        multiplier = new_weight / 100.0
        new_cal = round(db_product.calories_per_100g * multiplier, 1)
        new_prot = round(db_product.protein_per_100g * multiplier, 1)
        new_fat = round(db_product.fat_per_100g * multiplier, 1)
        new_carb = round(db_product.carbs_per_100g * multiplier, 1)

        # Оновлюємо ітем
        meal_item.grams = new_weight
        meal_item.calculated_calories = new_cal
        meal_item.calculated_protein = new_prot
        meal_item.calculated_fat = new_fat
        meal_item.calculated_carbs = new_carb

        # Додаємо нові значення до загального прийому
        meal.total_calories += new_cal
        meal.total_protein += new_prot
        meal.total_fat += new_fat
        meal.total_carbs += new_carb

        await session.commit()
        return {
            "status": "success",
            "food_name": meal_item.food_name,
            "new_weight": new_weight,
            "new_cal": new_cal,
        }
