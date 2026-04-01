from typing import Any, Optional

from app.schemas.food import FoodItemDTO, FoodSourceType


class FoodItemMapper:
    """Mapper for transforming external data into typed FoodItemDTO objects."""

    @staticmethod
    def apply_parsed_amounts(
        items: list[FoodItemDTO], parsed_data: dict[str, Any] | None
    ) -> None:
        """Update amount and unit fields in-place on each DTO."""
        if not parsed_data:
            return

        for item in items:
            item.amount = parsed_data["amount"]
            item.unit = parsed_data["unit"]

    @classmethod
    def convert_db_product_to_item(
        cls,
        db_product: Any,
        parsed_data: Optional[dict[str, Any]] = None,
        source: FoodSourceType = "rapidfuzz_db",
    ) -> FoodItemDTO:
        """Convert a DB product model to a FoodItemDTO, optionally applying parsed amounts."""
        grams_per_unit = db_product.default_weight or 100.0
        amount = parsed_data.get("amount", 100.0) if parsed_data else 100.0
        unit = parsed_data.get("unit", "г") if parsed_data else "г"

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
