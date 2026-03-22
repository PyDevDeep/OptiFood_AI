from typing import Any, Optional

from app.schemas.food import FoodItemDTO, FoodSourceType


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

    @classmethod
    def convert_db_product_to_item(
        cls,
        db_product: Any,
        parsed_data: Optional[dict] = None,
        source: FoodSourceType = "rapidfuzz_db",  # <-- Використовуємо правильний тип
    ) -> FoodItemDTO:
        """Універсальна трансформація моделі БД у DTO."""
        grams_per_unit = db_product.default_weight or 100.0
        amount = parsed_data.get("amount", 100.0) if parsed_data else 100.0
        unit = parsed_data.get("unit", "г") if parsed_data else "г"

        if unit in ["шт", "штук"] and grams_per_unit <= 1.0:
            grams_per_unit = 100.0

        return FoodItemDTO(
            name=db_product.name,
            brand=db_product.brand,
            barcode=db_product.barcode,
            calories_per_100g=db_product.calories_per_100g,
            protein_per_100g=db_product.protein_per_100g,
            fat_per_100g=db_product.fat_per_100g,
            carbs_per_100g=db_product.carbs_per_100g,
            source=source,
            grams_per_unit=grams_per_unit,
            amount=amount,
            unit=unit,
        )
