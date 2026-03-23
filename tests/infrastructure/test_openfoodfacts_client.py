import asyncio
from unittest.mock import AsyncMock

import aiohttp
import pytest

from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient
from app.schemas.food import FoodItemDTO


class TestOpenFoodFactsClient:
    @pytest.fixture
    def mock_session(self):
        """Створюємо мок aiohttp сесії."""
        return AsyncMock(spec=aiohttp.ClientSession)

    @pytest.mark.asyncio
    async def test_fetch_product_success(self, mock_session):
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json.return_value = {
            "status": 1,
            "product": {
                "product_name_uk": "Снікерс",
                "brands": "Mars",
                "nutriments": {
                    "energy-kcal_100g": 490,
                    "proteins_100g": 8.6,
                    "fat_100g": 23.0,
                    "carbohydrates_100g": 60.0,
                },
                "product_quantity": 50.0,
            },
        }
        mock_response.__aenter__.return_value = mock_response
        mock_session.get.return_value = mock_response

        client = OpenFoodFactsClient(session=mock_session)
        # ВИПРАВЛЕНО: Викликаємо новий метод з locale
        result = await client.fetch_product("5000159461122", locale="uk")

        # ВИПРАВЛЕНО: Тепер перевіряємо атрибути об'єкта FoodItemDTO
        assert isinstance(result, FoodItemDTO)
        assert result.name == "Снікерс"
        assert result.brand == "Mars"
        assert result.calories_per_100g == 481.4
        assert result.protein_per_100g == 8.6
        assert result.fat_per_100g == 23.0
        assert result.carbs_per_100g == 60.0
        assert result.grams_per_unit == 50.0
        mock_session.get.assert_called_once()

    @pytest.mark.asyncio
    async def test_fetch_product_not_found(self, mock_session):
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json.return_value = {
            "status": 0,
            "status_verbose": "product not found",
            # Немає ключа "product"
        }
        mock_response.__aenter__.return_value = mock_response
        mock_session.get.return_value = mock_response

        client = OpenFoodFactsClient(session=mock_session)
        result = await client.fetch_product("000000000", locale="uk")

        # ВИПРАВЛЕНО: Тепер метод повертає None, а не {}
        assert result is None

    @pytest.mark.asyncio
    async def test_fetch_product_timeout(self, mock_session):
        mock_session.get.side_effect = asyncio.TimeoutError()

        client = OpenFoodFactsClient(session=mock_session)
        result = await client.fetch_product("123456789", locale="uk")
        assert result is None

    @pytest.mark.asyncio
    async def test_fetch_product_http_error(self, mock_session):
        mock_response = AsyncMock()
        mock_response.status = 502
        mock_response.__aenter__.return_value = mock_response
        mock_session.get.return_value = mock_response

        client = OpenFoodFactsClient(session=mock_session)
        result = await client.fetch_product("123456789", locale="uk")
        assert result is None
