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
    @pytest.fixture
    def mock_cache(self):
        return AsyncMock()

    @pytest.fixture
    def mock_fuzzy(self):
        return MagicMock()

    @pytest.fixture
    def mock_vector(self):
        return AsyncMock()

    @pytest.fixture
    def text_pipeline(self, mock_cache, mock_fuzzy, mock_vector):
        """Ін'єктуємо моки портів безпосередньо у пайплайн."""
        return TextRecognitionPipeline(
            cache=mock_cache,
            fuzzy_index=mock_fuzzy,
            vector_store=mock_vector,
            rule_provider=MagicMock(),  # <-- ДОДАНО: передаємо фейковий провайдер правил
        )

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_execute_found_in_cache(
        self, mock_parser, text_pipeline, mock_cache, mock_uow
    ):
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
        mock_cache.get_cached_food.return_value = [cached_item]

        result = await text_pipeline.execute(mock_uow, "150г яблука", "uk")

        mock_cache.get_cached_food.assert_called_once_with("яблуко")
        assert len(result) == 1
        assert result[0].name == "Яблуко"
        assert result[0].amount == 150.0

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.FoodItemMapper")
    async def test_execute_found_in_fuzzy_db(
        self, mock_mapper, mock_parser, text_pipeline, mock_cache, mock_fuzzy, mock_uow
    ):
        mock_parser.parse_simple_query.return_value = {
            "food_name": "банан",
            "amount": 2.0,
            "unit": "шт",
        }
        mock_parser.is_complex_query.return_value = False

        mock_cache.get_cached_food.return_value = None
        mock_fuzzy.search.return_value = 42

        db_product_mock = MagicMock()
        mock_uow.products.get_product_by_id.return_value = db_product_mock

        dto_mock = FoodItemDTO(
            name="Банан", brand=None, source="rapidfuzz_db", amount=2.0
        )
        mock_mapper.convert_db_product_to_item.return_value = dto_mock

        result = await text_pipeline.execute(mock_uow, "2 шт банани", "uk")

        assert len(result) == 1
        assert result[0].name == "Банан"
        mock_uow.products.get_product_by_id.assert_called_once_with(42)
        mock_cache.set_cached_food.assert_called_once()

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_execute_not_food_error(self, mock_parser, text_pipeline, mock_uow):
        mock_parser.parse_simple_query.side_effect = DomainError("not_food")

        with pytest.raises(RecognitionFailedError) as exc:
            await text_pipeline.execute(mock_uow, "привіт", "uk")

        assert str(exc.value) == "recognition-failed"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.AIService")
    @patch("app.core.services.recognition_service.analyze_food_text")
    async def test_execute_fallback_to_llm(
        self,
        mock_analyze_llm,
        mock_ai_service,
        mock_parser,
        text_pipeline,
        mock_cache,
        mock_fuzzy,
        mock_vector,
        mock_uow,
    ):
        mock_parser.parse_simple_query.return_value = {
            "food_name": "піца",
            "amount": 100.0,
        }
        mock_parser.is_complex_query.return_value = False

        mock_cache.get_cached_food.return_value = None
        mock_fuzzy.search.return_value = None
        mock_ai_service.generate_embedding = AsyncMock(return_value=[0.1, 0.2])
        mock_vector.search_food.return_value = None

        llm_item = FoodItemDTO(
            name="Піца Маргарита", brand=None, source="openai_text", amount=100.0
        )
        mock_analyze_llm.return_value = [llm_item]

        result = await text_pipeline.execute(mock_uow, "100г піца", "uk")

        assert len(result) == 1
        assert result[0].source == "openai_text"
        mock_analyze_llm.assert_called_once()
        mock_cache.set_cached_food.assert_called()


class TestImageRecognitionPipeline:
    @pytest.fixture
    def mock_external_client(self):
        return AsyncMock()

    @pytest.fixture
    def image_pipeline(self, mock_external_client):
        return ImageRecognitionPipeline(external_client=mock_external_client)

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    async def test_execute_barcode_in_local_db(
        self, mock_to_thread, image_pipeline, mock_uow
    ):
        mock_to_thread.return_value = "123456789"

        local_product = MagicMock()
        local_product.name = "Кола"
        local_product.brand = None
        local_product.barcode = "123456789"
        local_product.calories_per_100g = 42.0
        local_product.protein_per_100g = 0.0
        local_product.fat_per_100g = 0.0
        local_product.carbs_per_100g = 10.6
        local_product.default_weight = 330.0

        mock_uow.products.get_real_product_by_barcode.return_value = local_product

        result = await image_pipeline.execute(mock_uow, b"fake_bytes", "uk")

        # Перевіряємо як поля об'єкта DTO, а не ключі словника
        assert result.barcode_found is True
        assert result.barcode == "123456789"
        assert result.product.name == "Кола"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    async def test_execute_barcode_in_off(
        self, mock_to_thread, image_pipeline, mock_external_client, mock_uow
    ):
        mock_to_thread.return_value = "987654321"
        mock_uow.products.get_real_product_by_barcode.return_value = None

        # ВИПРАВЛЕНО: Мокаємо новий метод та повертаємо чистий DTO, як цього вимагає IExternalFoodClient
        mock_external_client.fetch_product.return_value = FoodItemDTO(
            name="Снікерс",
            brand="Mars",
            calories_per_100g=500.0,
            protein_per_100g=0.0,
            fat_per_100g=0.0,
            carbs_per_100g=0.0,
            source="openfoodfacts",
        )

        # Тепер image_pipeline отримає правильний DTO і Pydantic не впаде
        result = await image_pipeline.execute(mock_uow, b"fake_bytes", "uk")

        # Додамо перевірки для впевнености
        assert result.barcode_found is True
        assert result.product.name == "Снікерс"
        assert result.product.calories_per_100g == 500.0

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    @patch("app.core.services.recognition_service.analyze_food_image")
    async def test_execute_vision_ai_fallback(
        self, mock_analyze_image, mock_to_thread, image_pipeline, mock_uow
    ):
        mock_to_thread.return_value = None

        vision_item = FoodItemDTO(
            name="Салат", brand=None, source="openai_vision", amount=200.0
        )
        mock_analyze_image.return_value = [vision_item]

        result = await image_pipeline.execute(mock_uow, b"fake_bytes", "uk")

        assert result.barcode_found is False
        assert len(result.items) == 1
        assert result.items[0].name == "Салат"
