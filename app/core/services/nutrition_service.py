import html
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.repositories.meal_repository import MealRepository


class NutritionService:
    """
    Ізольована бізнес-логіка.
    Жодних SQL-запитів, тільки розрахунки макросів та підготовка даних для БД.
    """

    @staticmethod
    def calculate_macros(item: dict) -> dict:
        """Рахує фінальну вагу та макроси на основі порцій."""
        amount = float(item.get("amount", 1.0))
        unit = item.get("unit", "г").lower()

        if unit in ["г", "гр", "грам", "мл", "ml", "g"]:
            weight = round(amount, 1)
        else:
            grams_per_unit = float(item.get("grams_per_unit", 100.0))
            weight = round(amount * grams_per_unit, 1)

        multiplier = weight / 100.0

        return {
            "weight": weight,
            "cal": round(item.get("calories_per_100g", 0) * multiplier, 1),
            "prot": round(item.get("protein_per_100g", 0) * multiplier, 1),
            "fat": round(item.get("fat_per_100g", 0) * multiplier, 1),
            "carb": round(item.get("carbs_per_100g", 0) * multiplier, 1),
        }

    @classmethod
    async def process_and_save_meal(
        cls, telegram_id: int, raw_items: list, session: AsyncSession
    ) -> dict:
        """Проганяє сирі ітеми через калькулятор і віддає в тупий репозиторій."""
        processed_items = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            calculated = cls.calculate_macros(item)
            processed_item = {**item, **calculated}
            processed_items.append(processed_item)

        if not processed_items:
            return {"status": "error", "message": "no_valid_items"}

        return await MealRepository.save_calculated_items(
            telegram_id, processed_items, session
        )

    @staticmethod
    def calculate_custom_weight(product: dict, weight: float) -> dict:
        """Ізольована математика для кастомної ваги."""
        multiplier = weight / 100.0
        return {
            "weight": weight,
            "cal": round(product["calories_per_100g"] * multiplier, 1),
            "prot": round(product["protein_per_100g"] * multiplier, 1),
            "fat": round(product["fat_per_100g"] * multiplier, 1),
            "carb": round(product["carbs_per_100g"] * multiplier, 1),
        }

    @classmethod
    async def update_item_weight(
        cls, item_id: int, new_weight: float, session: AsyncSession
    ) -> dict:
        """Бізнес-логіка перерахунку макросів прийому їжі при зміні ваги."""
        # 1. Отримуємо заблоковані дані з тупого репозиторію
        meal_item, db_product, meal = await MealRepository.get_locked_item_data(
            item_id, session
        )

        # ЖОРСТКА ПЕРЕВІРКА ВСІХ СУТНОСТЕЙ ДЛЯ PYLANCE
        if not meal_item or not db_product or not meal:
            return {"status": "error", "message": "data_integrity_error"}

        # Тепер Pylance гарантовано знає, що meal та db_product не None
        # 2. Віднімаємо старі значення
        meal.total_calories -= meal_item.calculated_calories
        meal.total_protein -= meal_item.calculated_protein
        meal.total_fat -= meal_item.calculated_fat
        meal.total_carbs -= meal_item.calculated_carbs

        # 3. Рахуємо нові значення
        calc = cls.calculate_custom_weight(
            {
                "calories_per_100g": db_product.calories_per_100g,
                "protein_per_100g": db_product.protein_per_100g,
                "fat_per_100g": db_product.fat_per_100g,
                "carbs_per_100g": db_product.carbs_per_100g,
            },
            new_weight,
        )

        # 4. Застосовуємо оновлення до моделей
        meal_item.grams = calc["weight"]
        meal_item.calculated_calories = calc["cal"]
        meal_item.calculated_protein = calc["prot"]
        meal_item.calculated_fat = calc["fat"]
        meal_item.calculated_carbs = calc["carb"]

        meal.total_calories += calc["cal"]
        meal.total_protein += calc["prot"]
        meal.total_fat += calc["fat"]
        meal.total_carbs += calc["carb"]

        await session.commit()
        return {
            "status": "success",
            "food_name": meal_item.food_name,
            "new_weight": new_weight,
            "new_cal": calc["cal"],
        }

    @staticmethod
    def validate_atwater(item: dict) -> bool:
        """
        Жорстка валідація галюцинацій LLM за системою Етвотера.
        Відсікає сміття до того, як воно потрапить у БД.
        """
        try:
            cal = float(item.get("calories_per_100g", 0))
            prot = float(item.get("protein_per_100g", 0))
            fat = float(item.get("fat_per_100g", 0))
            carb = float(item.get("carbs_per_100g", 0))
        except (ValueError, TypeError):
            return False

        calculated_cal = (prot * 4) + (carb * 4) + (fat * 9)

        # 1. Захист від критичних галюцинацій: калорії є, а макросів нуль
        if cal > 50 and calculated_cal == 0:
            return False

        # 2. Допуск на похибку: 30% (через клітковину, алкоголь або округлення LLM)
        if cal > 0:
            error_margin = abs(cal - calculated_cal) / cal
            if error_margin > 0.30:
                return False

        # 3. Захист від від'ємних значень
        if any(v < 0 for v in [cal, prot, fat, carb]):
            return False

        return True

    @staticmethod
    def sanitize_llm_text(item: dict) -> dict:
        """
        Броня від галюцинацій у текстових полях.
        Захищає БД від переповнення та Telegram від HTML-ін'єкцій.
        """
        name = str(item.get("name", "Невідомий продукт"))
        brand = str(item.get("brand", "AI_Generated"))

        # 1. Вирізаємо потенційно небезпечні для Telegram HTML-теги
        name = re.sub(r"<[^>]*>", "", name)
        brand = re.sub(r"<[^>]*>", "", brand)

        # 2. Екрануємо залишки спецсимволів (&, <, >), щоб не зламати ParseMode.HTML
        name = html.escape(name)
        brand = html.escape(brand)

        # 3. Жорстко обрізаємо довжину під ліміти SQLAlchemy (String(255) та String(100))
        # Залишаємо запас у кілька символів
        item["name"] = name[:250].strip()
        item["brand"] = brand[:95].strip()

        return item

    @staticmethod
    def map_openfoodfacts_data(barcode: str, raw_product: dict) -> dict:
        """Адаптер: перетворює сирі дані OFF у внутрішній стандартизований словник."""
        nutriments = raw_product.get("nutriments", {})

        # Бізнес-логіка дефолтної ваги
        default_weight = raw_product.get("product_quantity")
        if not default_weight:
            default_weight = 100.0

        item = {
            "name": str(raw_product.get("product_name", "Невідомий продукт")),
            "brand": str(raw_product.get("brands", "Невідомий бренд")),
            "barcode": barcode,
            "calories_per_100g": float(nutriments.get("energy-kcal_100g", 0.0)),
            "protein_per_100g": float(nutriments.get("proteins_100g", 0.0)),
            "fat_per_100g": float(nutriments.get("fat_100g", 0.0)),
            "carbs_per_100g": float(nutriments.get("carbohydrates_100g", 0.0)),
            "default_weight": float(default_weight),
            "source": "openfoodfacts",
        }

        # Проганяємо через наш створений раніше санітайзер тексту!
        return NutritionService.sanitize_llm_text(item)
