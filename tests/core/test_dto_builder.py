from unittest.mock import MagicMock

import pytest

from app.core.skills.dto_builder import FoodItemMapper
from app.schemas.food import FoodItemDTO


class TestFoodItemMapper:
    def test_apply_parsed_amounts(self):
        """Перевіряє IN-PLACE оновлення кількості та одиниць виміру."""
        items = [
            FoodItemDTO(
                name="Банан",
                brand=None,
                source="ai",
                amount=100.0,
                unit="г",
                grams_per_unit=1.0,
            )
        ]
        parsed_data = {"amount": 2.0, "unit": "шт"}

        FoodItemMapper.apply_parsed_amounts(items, parsed_data)

        # Перевіряємо, що дані змінилися
        assert items[0].amount == 2.0
        assert items[0].unit == "шт"
        # Перевіряємо логіку запобіжника: якщо одиниця "шт", а вага 1.0, вона має стати 100.0
        assert items[0].grams_per_unit == 100.0

    def test_apply_parsed_amounts_none(self):
        """Перевіряє, що функція не падає, якщо parsed_data порожній."""
        items = [
            FoodItemDTO(name="Яблуко", brand=None, source="ai", amount=150.0, unit="г")
        ]
        FoodItemMapper.apply_parsed_amounts(items, None)
        assert items[0].amount == 150.0

    def test_convert_db_product_to_item(self):
        """Перевіряє трансформацію ORM-моделі БД у DTO."""
        mock_db_product = MagicMock()
        mock_db_product.name = "Сир"
        mock_db_product.brand = "Комо"
        mock_db_product.barcode = "111"
        mock_db_product.calories_per_100g = 300.0
        mock_db_product.protein_per_100g = 20.0
        mock_db_product.fat_per_100g = 25.0
        mock_db_product.carbs_per_100g = 0.0
        mock_db_product.default_weight = 150.0

        parsed_data = {"amount": 2.0, "unit": "шт"}

        dto = FoodItemMapper.convert_db_product_to_item(mock_db_product, parsed_data)

        assert dto.name == "Сир"
        assert dto.amount == 2.0
        assert dto.unit == "шт"
        assert dto.grams_per_unit == 150.0
        assert dto.source == "rapidfuzz_db"
