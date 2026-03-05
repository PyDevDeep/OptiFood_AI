from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import Meal, MealItem, Product, User


class MealRepository:
    """
    Ізольований шар доступу до даних (Data Access Layer) для роботи зі щоденником харчування.
    Тут виконуються всі прямі SQL-запити та математичні операції з макросами.
    """

    @staticmethod
    async def get_user_by_tg_id(telegram_id: int, session: AsyncSession) -> User | None:
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        return (await session.execute(user_stmt)).scalar_one_or_none()

    @staticmethod
    async def find_product_by_name(
        food_name: str, session: AsyncSession
    ) -> Product | None:
        """
        Level 2 AI Pipeline: Локальний пошук у БД через Fuzzy Search (pg_trgm).
        Шукає продукти з відсотком збігу понад 30% і сортує від найбільш релевантного.
        """
        # Поріг схожості (0.3 = 30% збігу триграм).
        # Якщо поставити занадто низько, почне видавати випадкові продукти.
        similarity_threshold = 0.3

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

            amount = float(item.get("amount", 1.0))
            unit = item.get("unit", "г").lower()

            if unit in ["г", "гр", "грам", "мл", "ml", "g"]:
                # Якщо одиниця виміру - грами/мл, то amount - це і є фінальна вага
                weight = round(amount, 1)
            else:
                # Якщо штуки/порції, множимо кількість на вагу однієї штуки (за замовчуванням 100г)
                grams_per_unit = float(item.get("grams_per_unit", 100.0))
                weight = round(amount * grams_per_unit, 1)

            multiplier = weight / 100.0

            cal = round(item.get("calories_per_100g", 0) * multiplier, 1)
            prot = round(item.get("protein_per_100g", 0) * multiplier, 1)
            fat = round(item.get("fat_per_100g", 0) * multiplier, 1)
            carb = round(item.get("carbs_per_100g", 0) * multiplier, 1)

            new_meal.total_calories += cal
            new_meal.total_protein += prot
            new_meal.total_fat += fat
            new_meal.total_carbs += carb

            # Безпечне отримання штрих-коду (захист від null/None з LLM)
            raw_barcode = item.get("barcode")
            barcode = str(raw_barcode).strip() if raw_barcode else ""
            db_product = None

            # 1. Шукаємо за штрих-кодом (тільки якщо він реально є)
            if barcode:
                prod_stmt = select(Product).where(Product.barcode == barcode).limit(1)
                db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

            # 2. Якщо штрих-коду немає, шукаємо існуючий еталон за ім'ям
            if not db_product:
                food_name = item.get("name", "Невідомо")
                name_stmt = select(Product).where(Product.name == food_name).limit(1)
                db_product = (await session.execute(name_stmt)).scalar_one_or_none()

            if not db_product:
                db_product = Product(
                    name=item.get("name", "Невідомо"),
                    brand=item.get("brand", "AI"),
                    barcode=item.get("barcode", ""),
                    calories_per_100g=item.get("calories_per_100g", 0),
                    protein_per_100g=item.get("protein_per_100g", 0),
                    fat_per_100g=item.get("fat_per_100g", 0),
                    carbs_per_100g=item.get("carbs_per_100g", 0),
                    source=item.get("source", "ai"),
                )
                session.add(db_product)
                await session.flush()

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
            await session.flush()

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
        db_user = await MealRepository.get_user_by_tg_id(telegram_id, session)
        if not db_user:
            return {"status": "error", "message": "user_not_found"}

        multiplier = weight / 100.0
        cal_portion = round(product["calories_per_100g"] * multiplier, 1)
        prot_portion = round(product["protein_per_100g"] * multiplier, 1)
        fat_portion = round(product["fat_per_100g"] * multiplier, 1)
        carb_portion = round(product["carbs_per_100g"] * multiplier, 1)

        # Безпечне отримання штрих-коду
        raw_barcode = product.get("barcode")
        barcode = str(raw_barcode).strip() if raw_barcode else ""
        db_product = None

        if barcode:
            prod_stmt = select(Product).where(Product.barcode == barcode).limit(1)
            db_product = (await session.execute(prod_stmt)).scalar_one_or_none()

        if not db_product:
            name_stmt = select(Product).where(Product.name == product["name"]).limit(1)
            db_product = (await session.execute(name_stmt)).scalar_one_or_none()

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

        meal.total_calories -= meal_item.calculated_calories
        meal.total_protein -= meal_item.calculated_protein
        meal.total_fat -= meal_item.calculated_fat
        meal.total_carbs -= meal_item.calculated_carbs

        multiplier = new_weight / 100.0
        new_cal = round(db_product.calories_per_100g * multiplier, 1)
        new_prot = round(db_product.protein_per_100g * multiplier, 1)
        new_fat = round(db_product.fat_per_100g * multiplier, 1)
        new_carb = round(db_product.carbs_per_100g * multiplier, 1)

        meal_item.grams = new_weight
        meal_item.calculated_calories = new_cal
        meal_item.calculated_protein = new_prot
        meal_item.calculated_fat = new_fat
        meal_item.calculated_carbs = new_carb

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
