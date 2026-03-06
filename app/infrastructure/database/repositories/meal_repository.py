from sqlalchemy import desc, func, or_, select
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

        # 1. Збираємо всі унікальні штрих-коди та назви для BULK-запиту
        barcodes_to_search = set()
        names_to_search = set()
        valid_items = []

        for item in items:
            if not isinstance(item, dict):
                continue
            valid_items.append(item)
            if item.get("barcode"):
                barcodes_to_search.add(str(item["barcode"]).strip())
            if item.get("name"):
                names_to_search.add(item["name"])

        # 2. Робимо ОДИН запит до БД замість N+1
        existing_products = {}
        if barcodes_to_search or names_to_search:
            conditions = []
            if barcodes_to_search:
                conditions.append(Product.barcode.in_(barcodes_to_search))
            if names_to_search:
                conditions.append(Product.name.in_(names_to_search))

            prod_stmt = select(Product).where(or_(*conditions))
            result = await session.execute(prod_stmt)

            # Будуємо словник для швидкого пошуку в пам'яті (пріоритет штрих-коду)
            for prod in result.scalars().all():
                if prod.barcode:
                    existing_products[f"bc_{prod.barcode}"] = prod
                existing_products[f"nm_{prod.name}"] = prod

        added_items = []

        # 3. Обробляємо ітеми
        for item in valid_items:
            amount = float(item.get("amount", 1.0))
            unit = item.get("unit", "г").lower()

            if unit in ["г", "гр", "грам", "мл", "ml", "g"]:
                weight = round(amount, 1)
            else:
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

            barcode = str(item.get("barcode", "")).strip()
            food_name = item.get("name", "Невідомо")

            # Шукаємо в пам'яті (за O(1))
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
                await (
                    session.flush()
                )  # Flush потрібен, щоб отримати db_product.id для MealItem
                # Додаємо в локальний кеш, щоб не дублювати, якщо в одному масиві два однакових нових продукти
                existing_products[f"nm_{food_name}"] = db_product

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
        """Збереження продукту з ручним введенням ваги (наприклад, після вибору з кнопок)."""
        db_user = await MealRepository.get_user_by_tg_id(telegram_id, session)
        if not db_user:
            return {"status": "error", "message": "user_not_found"}

        multiplier = weight / 100.0
        cal_portion = round(product["calories_per_100g"] * multiplier, 1)
        prot_portion = round(product["protein_per_100g"] * multiplier, 1)
        fat_portion = round(product["fat_per_100g"] * multiplier, 1)
        carb_portion = round(product["carbs_per_100g"] * multiplier, 1)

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
                default_weight=100.0,  # Захист NOT NULL
                confidence_score=1.0,  # Захист NOT NULL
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
        """Оновлення ваги вже існуючого ітема з перерахунком макросів прийому їжі."""

        # ОПТИМІЗАЦІЯ + БЛОКУВАННЯ: Витягуємо MealItem, Product та Meal одним JOIN-запитом
        # та блокуємо ці рядки (Pessimistic Locking) для уникнення Race Conditions.
        stmt = (
            select(MealItem, Product, Meal)
            .join(Product, MealItem.product_id == Product.id)
            .join(Meal, MealItem.meal_id == Meal.id)
            .where(MealItem.id == item_id)
            .with_for_update()
        )

        result = await session.execute(stmt)
        row = result.first()

        if not row:
            return {"status": "error", "message": "data_integrity_error"}

        # Розпаковуємо результат
        meal_item, db_product, meal = row.tuple()

        # Віднімаємо старі значення від загальної суми прийому їжі [cite: 210]
        meal.total_calories -= meal_item.calculated_calories
        meal.total_protein -= meal_item.calculated_protein
        meal.total_fat -= meal_item.calculated_fat
        meal.total_carbs -= meal_item.calculated_carbs

        # Розраховуємо нові значення на основі нової ваги [cite: 210-211]
        multiplier = new_weight / 100.0
        new_cal = round(db_product.calories_per_100g * multiplier, 1)
        new_prot = round(db_product.protein_per_100g * multiplier, 1)
        new_fat = round(db_product.fat_per_100g * multiplier, 1)
        new_carb = round(db_product.carbs_per_100g * multiplier, 1)

        # Оновлюємо сам MealItem [cite: 211]
        meal_item.grams = new_weight
        meal_item.calculated_calories = new_cal
        meal_item.calculated_protein = new_prot
        meal_item.calculated_fat = new_fat
        meal_item.calculated_carbs = new_carb

        # Додаємо нові значення до загальної суми прийому їжі [cite: 211-212]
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
