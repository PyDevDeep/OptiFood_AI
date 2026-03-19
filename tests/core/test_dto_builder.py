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

    def test_convert_vector_to_item(self):
        """Перевіряє мапінг метаданих з Pinecone у строгий DTO."""
        vector_metadata = {
            "name": "Авокадо",
            "brand": "Hass",
            "calories_per_100g": 160,
            "protein_per_100g": 2.0,
            "fat_100g": 14.66,
            "carbs_per_100g": 8.53,
            "default_weight": 200.0,
            "barcode": "123456789",
        }
        parsed_data = {"amount": 0.5, "unit": "шт"}

        dto = FoodItemMapper.convert_vector_to_item(vector_metadata, parsed_data)

        assert isinstance(dto, FoodItemDTO)
        assert dto.name == "Авокадо"
        assert dto.brand == "Hass"
        assert dto.fat_per_100g == 14.66
        assert dto.amount == 0.5
        assert dto.unit == "шт"
        assert dto.grams_per_unit == 200.0
        assert dto.source == "vector_db"

    def test_map_openfoodfacts_data_full(self):
        """Перевіряє коректний мапінг повного JSON від OpenFoodFacts."""
        raw_product = {
            "product_name_uk": "Кола",
            "brands": "Coca-Cola",
            "product_quantity": "330",
            "nutriments": {
                "energy-kcal_100g": 42.0,
                "proteins_100g": 0.0,
                "fat_100g": 0.0,
                "carbohydrates_100g": 10.6,
            },
        }
        barcode = "5449000000996"

        dto = FoodItemMapper.map_openfoodfacts_data(barcode, raw_product)

        assert dto.name == "Кола"
        assert dto.brand == "Coca-Cola"
        assert dto.barcode == barcode
        assert dto.calories_per_100g == 42.0
        assert dto.carbs_per_100g == 10.6
        assert dto.grams_per_unit == 330.0
        assert dto.source == "openfoodfacts"

    def test_map_openfoodfacts_data_empty(self):
        """Перевіряє мапінг, якщо OFF повернув напівпорожній JSON (бракує полів)."""
        raw_product = {}
        barcode = "00000"

        dto = FoodItemMapper.map_openfoodfacts_data(barcode, raw_product)

        assert dto.name == "Unknown"
        assert dto.brand is None
        assert dto.calories_per_100g == 0.0
        assert dto.grams_per_unit == 100.0  # fallback значення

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
