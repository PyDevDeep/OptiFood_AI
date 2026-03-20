import asyncio
from unittest.mock import AsyncMock

import aiohttp
import pytest

from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient


class TestOpenFoodFactsClient:
    @pytest.fixture
    def mock_session(self):
        """Створюємо мок aiohttp сесії."""
        return AsyncMock(spec=aiohttp.ClientSession)

    @pytest.mark.asyncio
    async def test_fetch_raw_product_success(self, mock_session):
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json.return_value = {
            "status": 1,
            "product": {
                "product_name_uk": "Снікерс",
                "nutriments": {"energy-kcal_100g": 490},
            },
        }
        mock_response.__aenter__.return_value = mock_response
        mock_session.get.return_value = mock_response

        client = OpenFoodFactsClient(session=mock_session)
        result = await client.fetch_raw_product("5000159461122")

        assert result is not None
        assert result.get("product_name_uk") == "Снікерс"
        assert result["nutriments"]["energy-kcal_100g"] == 490
        mock_session.get.assert_called_once()

    @pytest.mark.asyncio
    async def test_fetch_raw_product_not_found(self, mock_session):
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json.return_value = {
            "status": 0,
            "status_verbose": "product not found",
        }
        mock_response.__aenter__.return_value = mock_response
        mock_session.get.return_value = mock_response

        client = OpenFoodFactsClient(session=mock_session)
        result = await client.fetch_raw_product("000000000")
        assert result == {}

    @pytest.mark.asyncio
    async def test_fetch_raw_product_timeout(self, mock_session):
        mock_session.get.side_effect = asyncio.TimeoutError()

        client = OpenFoodFactsClient(session=mock_session)
        result = await client.fetch_raw_product("123456789")
        assert result is None

    @pytest.mark.asyncio
    async def test_fetch_raw_product_http_error(self, mock_session):
        mock_response = AsyncMock()
        mock_response.status = 502
        mock_response.__aenter__.return_value = mock_response
        mock_session.get.return_value = mock_response

        client = OpenFoodFactsClient(session=mock_session)
        result = await client.fetch_raw_product("123456789")
        assert result is None
