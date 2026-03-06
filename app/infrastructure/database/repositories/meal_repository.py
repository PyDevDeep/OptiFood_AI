from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.database.models import Meal, MealItem, Product, User

class MealRepository:
    """Ізольований шар доступу до даних (Data Access Layer)."""

    @staticmethod
    async def get_user_by_tg_id(telegram_id: int, session: AsyncSession) -> User | None:
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        return (await session.execute(user_stmt)).scalar_one_or_none()

    @staticmethod
    async def find_product_by_name(food_name: str, session: AsyncSession) -> Product | None:
        similarity_threshold = 0.2
        stmt = (
            select(Product)
            .where(func.similarity(Product.name, food_name) > similarity_threshold)
            .order_by(desc(func.similarity(Product.name, food_name)))
            .limit(1)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def save_parsed_items(telegram_id: int, items: list, session: AsyncSession) -> dict:
        db_user = await MealRepository.get_user_by_tg_id(telegram_id, session)
        if not db_user:
            return {"status": "error", "message": "user_not_found"}

        # ПЕРЕВІРКА 1: Явно ініціалізуємо нулями, щоб уникнути NULL у SQLAlchemy сесії
        new_meal = Meal(
            user_id=db_user.id,
            total_calories=0.0,
            total_protein=0.0,
            total_fat=0.0,
            total_carbs=0.0
        )
        session.add(new_meal)
        await session.flush()

        added_items = []
        for item in items:
            weight = item.get("weight") or round(
                float(item["amount"]) * float(item.get("grams_per_unit", 1.0)), 1
            )
            multiplier = weight / 100.0

            cal = round(item.get("calories_per_100g", 0) * multiplier, 1)
            prot = round(item.get("protein_per_100g", 0) * multiplier, 1)
            fat = round(item.get("fat_per_100g", 0) * multiplier, 1)
            carb = round(item.get("carbs_per_100g", 0) * multiplier, 1)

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
                    default_weight=100.0,
                    confidence_score=1.0 # Забезпечуємо Not Null для Product
                )
                session.add(db_product)
                await session.flush()

            # ПЕРЕВІРКА 2: Всі розраховані поля MealItem мають бути Not Null
            meal_item = MealItem(
                meal_id=new_meal.id,
                product_id=db_product.id,
                food_name=db_product.name,
                grams=weight,
                calculated_calories=cal,
                calculated_protein=prot,
                calculated_fat=fat,
                calculated_carbs=carb
            )
            session.add(meal_item)
            
            new_meal.total_calories += cal
            new_meal.total_protein += prot
            new_meal.total_fat += fat
            new_meal.total_carbs += carb

            added_items.append({
                "id": meal_item.id,
                "name": meal_item.food_name,
                "weight": weight, "cal": cal, "prot": prot, "fat": fat, "carb": carb
            })

        await session.commit()
        return {
            "status": "success",
            "meal_id": new_meal.id,
            "total_calories": round(new_meal.total_calories, 1),
            "items": added_items
        }

    # Метод update_item_weight та save_custom_weight_meal 
    # вже мають коректну логіку перерахунку, тому потребують лише 
    # уваги до Not Null при створенні нових Product