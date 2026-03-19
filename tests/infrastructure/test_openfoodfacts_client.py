import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient


class TestOpenFoodFactsClient:
    @pytest.mark.asyncio
    @patch(
        "app.infrastructure.external_api.openfoodfacts_client.aiohttp.ClientSession.get"
    )
    async def test_fetch_raw_product_success(self, mock_get):
        """Перевіряє успішне отримання даних про продукт."""
        # Мокаємо асинхронний контекстний менеджер aiohttp
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json.return_value = {
            "status": 1,
            "product": {
                "product_name_uk": "Снікерс",
                "nutriments": {"energy-kcal_100g": 490},
            },
        }
        # Magic-методи для async with
        mock_response.__aenter__.return_value = mock_response
        mock_get.return_value = mock_response

        result = await OpenFoodFactsClient.fetch_raw_product("5000159461122")

        assert result is not None
        assert result.get("product_name_uk") == "Снікерс"
        assert result["nutriments"]["energy-kcal_100g"] == 490
        mock_get.assert_called_once()

    @pytest.mark.asyncio
    @patch(
        "app.infrastructure.external_api.openfoodfacts_client.aiohttp.ClientSession.get"
    )
    async def test_fetch_raw_product_not_found(self, mock_get):
        """Перевіряє обробку ситуації, коли штрихкод не знайдено в базі OFF."""
        mock_response = AsyncMock()
        # OpenFoodFacts часто повертає 200 OK, але status: 0 всередині JSON
        mock_response.status = 200
        mock_response.json.return_value = {
            "status": 0,
            "status_verbose": "product not found",
        }
        mock_response.__aenter__.return_value = mock_response
        mock_get.return_value = mock_response

        result = await OpenFoodFactsClient.fetch_raw_product("000000000")

        # Клієнт повинен мовчки повернути None, щоб пайплайн пішов шукати у Vision AI
        assert result == {}

    @pytest.mark.asyncio
    @patch(
        "app.infrastructure.external_api.openfoodfacts_client.aiohttp.ClientSession.get"
    )
    async def test_fetch_raw_product_timeout(self, mock_get):
        """Перевіряє стійкість до відвалу зовнішнього сервера (Timeout)."""
        # Імітуємо зависання мережі
        mock_get.side_effect = asyncio.TimeoutError()

        result = await OpenFoodFactsClient.fetch_raw_product("123456789")

        # Замість того щоб "покласти" воркер помилкою 500, клієнт має відловити таймаут і повернути None
        assert result is None

    @pytest.mark.asyncio
    @patch(
        "app.infrastructure.external_api.openfoodfacts_client.aiohttp.ClientSession.get"
    )
    async def test_fetch_raw_product_http_error(self, mock_get):
        """Перевіряє реакцію на 500/502/504 помилки сервера OFF."""
        mock_response = AsyncMock()
        mock_response.status = 502  # Bad Gateway
        mock_response.__aenter__.return_value = mock_response
        mock_get.return_value = mock_response

        result = await OpenFoodFactsClient.fetch_raw_product("123456789")

        assert result is None
