from unittest.mock import AsyncMock, MagicMock

import pytest

from app.infrastructure.database.models import Product
from app.infrastructure.database.repositories.product_repository import (
    ProductRepository,
)
from app.schemas.food import FoodItemDTO


class TestProductRepository:
    @pytest.mark.asyncio
    async def test_get_or_create_bulk_key_mapping(self):
        """
        Перевіряє правильність генерації ключів (bc_ та nm_)
        для нових продуктів під час масового збереження.
        Це захист від бага з product_id = NULL.
        """
        # 1. Мокаємо сесію SQLAlchemy
        mock_session = AsyncMock()
        mock_session.add = MagicMock()

        # Складна структура моку для імітації await session.execute(...).scalars().all()
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []  # Імітуємо, що в базі ще немає цих продуктів
        mock_execute_result = MagicMock()
        mock_execute_result.scalars.return_value = mock_scalars
        mock_session.execute.return_value = mock_execute_result

        repo = ProductRepository(mock_session)

        # 2. Формуємо вхідні дані: один продукт зі штрихкодом, інший - без
        items_data = [
            {
                "name": "Кола",
                "barcode": "123456789",
                "calories_per_100g": 42.0,
                "protein_per_100g": 0.0,
                "fat_per_100g": 0.0,
                "carbs_per_100g": 10.6,
                "grams_per_unit": 330.0,
                "source": "openfoodfacts",
            },
            {
                "name": "Яблуко",
                "barcode": None,
                "calories_per_100g": 52.0,
                "protein_per_100g": 0.3,
                "fat_per_100g": 0.2,
                "carbs_per_100g": 14.0,
                "grams_per_unit": 150.0,
                "source": "ai",
            },
        ]

        # 3. Виконуємо метод
        dto_list = [FoodItemDTO(**item) for item in items_data]
        result = await repo.get_or_create_bulk(dto_list)
        # 4. Жорсткі перевірки контракту
        assert mock_session.add.call_count == 2, (
            "Обидва нових продукти мали бути додані в сесію"
        )

        # Перевіряємо, чи словник містить правильні ключі.
        # Якщо цей асерт впаде — баг з product_id=NULL повернувся.
        assert "bc_123456789" in result, (
            "Продукт зі штрихкодом зберігся під неправильним ключем!"
        )
        assert "nm_Яблуко" in result, (
            "Продукт без штрихкоду зберігся під неправильним ключем!"
        )

        # Перевіряємо цілісність самих об'єктів
        assert isinstance(result["bc_123456789"], Product)
        assert result["bc_123456789"].name == "Кола"
        assert result["nm_Яблуко"].name == "Яблуко"
