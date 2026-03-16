from app.core.constants import MAX_BRAND_NAME_LENGTH, MAX_FOOD_NAME_LENGTH
from app.schemas.food import FoodItemDTO


class FoodItemMapper:
    """Мапер для трансформації зовнішніх даних у типізований DTO."""

    @staticmethod
    def apply_parsed_amounts(
        items: list[FoodItemDTO], parsed_data: dict | None
    ) -> None:
        """Оновлює кількість та одиниці виміру IN-PLACE для DTO об'єктів."""
        if not parsed_data:
            return

        for item in items:
            item.amount = parsed_data["amount"]
            item.unit = parsed_data["unit"]

            if parsed_data["unit"] in ["шт", "штук"] and item.grams_per_unit <= 1.0:
                item.grams_per_unit = 100.0

    @staticmethod
    def convert_vector_to_item(
        vector_metadata: dict, parsed_data: dict | None
    ) -> FoodItemDTO:
        amount = parsed_data["amount"] if parsed_data else 100.0
        unit = parsed_data["unit"] if parsed_data else "г"

        grams_per_unit = 1.0
        if unit != "г":
            grams_per_unit = float(vector_metadata.get("default_weight", 100.0))
            if unit in ["шт", "штук"] and grams_per_unit <= 1.0:
                grams_per_unit = 100.0

        # Повертаємо строгий DTO
        return FoodItemDTO(
            name=vector_metadata.get("name", "Unknown"),
            brand=vector_metadata.get("brand", "Vector DB"),
            calories_per_100g=float(vector_metadata.get("calories_per_100g", 0)),
            protein_per_100g=float(vector_metadata.get("protein_per_100g", 0)),
            fat_per_100g=float(vector_metadata.get("fat_per_100g", 0)),
            carbs_per_100g=float(vector_metadata.get("carbs_per_100g", 0)),
            barcode=vector_metadata.get("barcode"),
            amount=amount,
            unit=unit,
            grams_per_unit=grams_per_unit,
            source="vector_db",
        )

    @staticmethod
    def map_openfoodfacts_data(barcode: str, raw_product: dict) -> FoodItemDTO:
        nutriments = raw_product.get("nutriments", {})
        default_weight = raw_product.get("product_quantity") or 100.0

        raw_name = (
            raw_product.get("product_name")
            or raw_product.get("product_name_en")
            or raw_product.get("generic_name")
        )

        brands_tags = raw_product.get("brands_tags")
        brand_from_tags = (
            brands_tags[0]
            if isinstance(brands_tags, list) and len(brands_tags) > 0
            else None
        )
        raw_brand = (
            raw_product.get("brands")
            or raw_product.get("brand_owner")
            or brand_from_tags
        )

        # Pydantic автоматично перевірить довжину, типи та зробить strip() через валідатор
        return FoodItemDTO(
            name=raw_name or "Unknown",
            brand=raw_brand,
            barcode=barcode,
            calories_per_100g=float(nutriments.get("energy-kcal_100g", 0.0)),
            protein_per_100g=float(nutriments.get("proteins_100g", 0.0)),
            fat_per_100g=float(nutriments.get("fat_100g", 0.0)),
            carbs_per_100g=float(nutriments.get("carbohydrates_100g", 0.0)),
            grams_per_unit=float(default_weight),
            source="openfoodfacts",
        )

    @classmethod
    def convert_db_product_to_item(
        cls, db_product, parsed_data: dict | None
    ) -> FoodItemDTO:
        grams_per_unit = db_product.default_weight if db_product.default_weight else 100.0
        amount = 100.0
        unit = "г"

        if parsed_data:
            amount = parsed_data.get("amount", amount)
            unit = parsed_data.get("unit", unit)
            if unit in ["шт", "штук"] and grams_per_unit <= 1.0:
                grams_per_unit = 100.0
        elif db_product.default_weight:  # Якщо в базі є дефолтна вага для штуки
            amount = 1.0
            unit = "шт"

        return FoodItemDTO(
            name=db_product.name,
            brand=db_product.brand,
            barcode=db_product.barcode,
            calories_per_100g=db_product.calories_per_100g,
            protein_per_100g=db_product.protein_per_100g,
            fat_per_100g=db_product.fat_per_100g,
            carbs_per_100g=db_product.carbs_per_100g,
            source="rapidfuzz_db", # Явно вказуємо, що знайшли через швидкий кеш
            grams_per_unit=grams_per_unit,
            amount=amount,
            unit=unit,
        )
