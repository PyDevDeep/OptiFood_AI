from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    TextRecognitionPipeline,
)
from app.schemas.food import FoodItemDTO


@pytest.fixture
def mock_uow():
    uow = AsyncMock()
    uow.products.get_product_by_id = AsyncMock()
    uow.products.get_real_product_by_barcode = AsyncMock()
    return uow


class TestTextRecognitionPipeline:
    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.FoodCache")
    async def test_execute_found_in_cache(self, mock_cache, mock_parser, mock_uow):
        """Перевіряє найшвидший шлях: продукт знайдено у швидкому кеші Redis (L1)."""
        mock_parser.parse_simple_query.return_value = {
            "food_name": "яблуко",
            "amount": 150.0,
            "unit": "г",
        }
        mock_parser.is_complex_query.return_value = False

        cached_item = FoodItemDTO(
            name="Яблуко",
            brand=None,
            source="ai",
            calories_per_100g=52.0,
            amount=100.0,
            unit="г",
        )
        # ВИПРАВЛЕНО: Явно вказуємо, що це асинхронний метод
        mock_cache.get_cached_food = AsyncMock(return_value=[cached_item])

        result = await TextRecognitionPipeline.execute(mock_uow, "150г яблука", "uk")

        mock_cache.get_cached_food.assert_called_once_with("яблуко")
        assert len(result) == 1
        assert result[0].name == "Яблуко"
        assert result[0].amount == 150.0

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.FoodCache")
    @patch("app.core.services.recognition_service.FuzzyProductIndex")
    @patch("app.core.services.recognition_service.FoodItemMapper")
    async def test_execute_found_in_fuzzy_db(
        self, mock_mapper, mock_fuzzy, mock_cache, mock_parser, mock_uow
    ):
        """Перевіряє пошук у локальній базі (L2) через Fuzzy Index, якщо кеш порожній."""
        mock_parser.parse_simple_query.return_value = {
            "food_name": "банан",
            "amount": 2.0,
            "unit": "шт",
        }
        mock_parser.is_complex_query.return_value = False

        # ВИПРАВЛЕНО: Асинхронні моки
        mock_cache.get_cached_food = AsyncMock(return_value=None)
        mock_cache.set_cached_food = AsyncMock()
        mock_fuzzy.search.return_value = 42

        db_product_mock = MagicMock()
        mock_uow.products.get_product_by_id.return_value = db_product_mock

        dto_mock = FoodItemDTO(
            name="Банан", brand=None, source="rapidfuzz_db", amount=2.0
        )
        mock_mapper.convert_db_product_to_item.return_value = dto_mock

        result = await TextRecognitionPipeline.execute(mock_uow, "2 шт банани", "uk")

        assert len(result) == 1
        assert result[0].name == "Банан"
        mock_uow.products.get_product_by_id.assert_called_once_with(42)
        mock_cache.set_cached_food.assert_called_once()

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_execute_not_food_error(self, mock_parser, mock_uow):
        """Перевіряє відмову парсера (Fail Fast), коли запит не є їжею."""
        mock_parser.parse_simple_query.side_effect = DomainError("not_food")

        with pytest.raises(RecognitionFailedError) as exc:
            await TextRecognitionPipeline.execute(mock_uow, "привіт", "uk")

        assert str(exc.value) == "recognition_failed"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.FoodCache")
    @patch("app.core.services.recognition_service.FuzzyProductIndex")
    @patch("app.core.services.recognition_service.AIService")
    @patch("app.core.services.recognition_service.VectorStore")
    @patch("app.core.services.recognition_service.analyze_food_text")
    async def test_execute_fallback_to_llm(
        self,
        mock_analyze_llm,
        mock_vector,
        mock_ai_service,
        mock_fuzzy,
        mock_cache,
        mock_parser,
        mock_uow,
    ):
        """Перевіряє останню лінію оборони — виклик LLM, коли всі бази мовчать."""
        mock_parser.parse_simple_query.return_value = {
            "food_name": "піца",
            "amount": 100.0,
        }
        mock_parser.is_complex_query.return_value = False

        # ВИПРАВЛЕНО: Асинхронні моки
        mock_cache.get_cached_food = AsyncMock(return_value=None)
        mock_cache.set_cached_food = AsyncMock()
        mock_fuzzy.search.return_value = None
        mock_ai_service.generate_embedding = AsyncMock(return_value=[0.1, 0.2])
        mock_vector.search_food = AsyncMock(return_value=None)
        mock_vector.save_food_from_dto = AsyncMock()

        llm_item = FoodItemDTO(
            name="Піца Маргарита", brand=None, source="openai_text", amount=100.0
        )
        # mock_analyze_llm вже є AsyncMock, бо ми патчили функцію, а не клас
        mock_analyze_llm.return_value = [llm_item]

        result = await TextRecognitionPipeline.execute(mock_uow, "100г піца", "uk")

        assert len(result) == 1
        assert result[0].source == "openai_text"
        mock_analyze_llm.assert_called_once()
        mock_cache.set_cached_food.assert_called()


class TestImageRecognitionPipeline:
    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    async def test_execute_barcode_in_local_db(self, mock_to_thread, mock_uow):
        """Перевіряє розпізнавання штрихкоду та миттєве знаходження в локальній БД."""
        mock_to_thread.return_value = "123456789"

        local_product = MagicMock()
        local_product.name = "Кола"
        # ВИПРАВЛЕНО: Явні типи для Pydantic, щоб уникнути ValidationError
        local_product.brand = None
        local_product.barcode = "123456789"
        local_product.calories_per_100g = 42.0
        local_product.protein_per_100g = 0.0
        local_product.fat_per_100g = 0.0
        local_product.carbs_per_100g = 10.6
        local_product.default_weight = 330.0

        mock_uow.products.get_real_product_by_barcode.return_value = local_product

        result = await ImageRecognitionPipeline.execute(mock_uow, b"fake_bytes", "uk")

        assert result["barcode_found"] is True
        assert result["barcode"] == "123456789"
        assert result["product"].name == "Кола"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    @patch("app.core.services.recognition_service.OpenFoodFactsClient")
    async def test_execute_barcode_in_off(self, mock_off, mock_to_thread, mock_uow):
        """Перевіряє фолбек на OpenFoodFacts, якщо штрихкоду немає локально."""
        mock_to_thread.return_value = "987654321"
        mock_uow.products.get_real_product_by_barcode.return_value = None

        # ВИПРАВЛЕНО: Асинхронний мок
        mock_off.fetch_raw_product = AsyncMock(
            return_value={
                "product_name_uk": "Снікерс",
                "nutriments": {"energy-kcal_100g": 500},
            }
        )

        result = await ImageRecognitionPipeline.execute(mock_uow, b"fake_bytes", "uk")

        assert result["barcode_found"] is True
        assert result["product"].name == "Снікерс"
        assert result["product"].source == "openfoodfacts"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    @patch("app.core.services.recognition_service.analyze_food_image")
    async def test_execute_vision_ai_fallback(
        self, mock_analyze_image, mock_to_thread, mock_uow
    ):
        """Перевіряє виклик Vision AI, якщо на фото немає штрихкоду."""
        mock_to_thread.return_value = None  # Штрихкоду немає

        vision_item = FoodItemDTO(
            name="Салат", brand=None, source="openai_vision", amount=200.0
        )
        mock_analyze_image.return_value = [vision_item]

        result = await ImageRecognitionPipeline.execute(mock_uow, b"fake_bytes", "uk")

        assert result["barcode_found"] is False
        assert len(result["items"]) == 1
        assert result["items"][0].name == "Салат"
