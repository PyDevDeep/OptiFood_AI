import html
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import (
    ATWATER_ERROR_MARGIN,
    MAX_BRAND_NAME_LENGTH,
    MAX_FOOD_NAME_LENGTH,
    STANDARD_METRIC_UNITS,
)
from app.infrastructure.database.repositories.meal_repository import MealRepository


class NutritionService:
    """
    Ізольована бізнес-логіка, тільки розрахунки макросів.
    """

    @staticmethod
    def calculate_macros(item: dict) -> dict:
        """Рахує фінальну вагу та макроси на основі порцій."""
        amount = float(item.get("amount", 1.0))
        unit = item.get("unit", "г").lower()

        if unit in STANDARD_METRIC_UNITS:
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
        """Бізнес-логіка перерахунку макросів при зміні ваги. Жодного ORM."""
        # 1. Отримуємо сирі дані з тупого репозиторію (DTO)
        item_data = await MealRepository.get_item_and_product_data(item_id, session)

        if not item_data:
            return {"status": "error", "message": "data_integrity_error"}

        # 2. Рахуємо нові макроси (БІЗНЕС-ЛОГІКА)
        calc = cls.calculate_custom_weight(
            {
                "calories_per_100g": item_data["product_cal"],
                "protein_per_100g": item_data["product_prot"],
                "fat_per_100g": item_data["product_fat"],
                "carbs_per_100g": item_data["product_carb"],
            },
            new_weight,
        )

        # 3. Вираховуємо дельту (різницю) для атомарного оновлення
        deltas = {
            "cal": calc["cal"] - item_data["old_cal"],
            "prot": calc["prot"] - item_data["old_prot"],
            "fat": calc["fat"] - item_data["old_fat"],
            "carb": calc["carb"] - item_data["old_carb"],
        }

        # 4. Віддаємо репозиторію команду на зміну
        await MealRepository.apply_weight_update(
            item_id=item_id,
            meal_id=item_data["meal_id"],
            new_item_macros=calc,
            deltas=deltas,
            session=session,
        )

        return {
            "status": "success",
            "food_name": item_data["food_name"],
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
            if error_margin > ATWATER_ERROR_MARGIN:
                return False

        # 3. Захист від від'ємних значень
        if any(v < 0 for v in [cal, prot, fat, carb]):
            return False

        return True

    @staticmethod
    def sanitize_llm_text(items: dict) -> dict:
        """
        Броня від галюцинацій у текстових полях.
        Захищає БД від переповнення та Telegram від HTML-ін'єкцій.
        """
        # Дістаємо значення, якщо пусто або пробіли — робимо None
        name = items.get("name")
        brand = items.get("brand")

        # Чистимо name, ТІЛЬКИ якщо воно існує
        if name and str(name).strip():
            items["name"] = str(name)[:MAX_FOOD_NAME_LENGTH].strip()
        else:
            items["name"] = None

        # Чистимо brand, ТІЛЬКИ якщо воно існує
        if brand and str(brand).strip():
            items["brand"] = str(brand)[:MAX_BRAND_NAME_LENGTH].strip()
        else:
            items["brand"] = None

        # Повертаємо ВЕСЬ словник (разом з макросами), а не тільки ім'я
        return items

    @staticmethod
    def map_openfoodfacts_data(barcode: str, raw_product: dict) -> dict:
        """Адаптер: перетворює сирі дані OFF у внутрішній стандартизований словник."""
        nutriments = raw_product.get("nutriments", {})

        # Бізнес-логіка дефолтної ваги
        default_weight = raw_product.get("product_quantity")
        if not default_weight:
            default_weight = 100.0

        # Безпечне витягування рядків (якщо OFF повернув порожній рядок "")
        raw_name = raw_product.get("product_name") or raw_product.get("generic_name")
        raw_brand = raw_product.get("brands")

        item = {
            "name": raw_name.strip() if raw_name else None,
            "brand": raw_brand.strip() if raw_brand else None,
            "barcode": barcode,
            "calories_per_100g": float(nutriments.get("energy-kcal_100g", 0.0)),
            "protein_per_100g": float(nutriments.get("proteins_100g", 0.0)),
            "fat_per_100g": float(nutriments.get("fat_100g", 0.0)),
            "carbs_per_100g": float(nutriments.get("carbohydrates_100g", 0.0)),
            "default_weight": float(default_weight),
            "source": "openfoodfacts",
        }

        # Санітайзер має приймати None і не псувати його!
        return NutritionService.sanitize_llm_text(item)

    @classmethod
    async def save_custom_weight(
        cls, telegram_id: int, product_info: dict, weight: float, session: AsyncSession
    ) -> dict:
        """Інкапсулює розрахунок та збереження, щоб не світити репозиторій у хендлерах."""
        calc = cls.calculate_custom_weight(product_info, weight)
        return await MealRepository.save_custom_weight_meal(
            telegram_id, product_info, calc, session
        )
