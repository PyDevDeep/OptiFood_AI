import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    ProductIndexer,
    TextRecognitionPipeline,
)
from app.schemas.food import FoodItemDTO


# Глобальна фікстура на рівні модуля
@pytest.fixture
def mock_product_provider():
    provider = AsyncMock()
    provider.get_by_id.return_value = None
    provider.get_by_barcode.return_value = None
    return provider


# НОВЕ: Глобальна фікстура для індексатора
@pytest.fixture
def mock_indexer():
    indexer = AsyncMock()
    indexer.index_items.return_value = None
    return indexer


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
    def text_pipeline(
        self, mock_cache, mock_fuzzy, mock_vector, mock_product_provider, mock_indexer
    ):
        """Ін'єктуємо моки портів безпосередньо у пайплайн."""
        # ВИПРАВЛЕНО: Додано передачу indexer
        return TextRecognitionPipeline(
            cache=mock_cache,
            fuzzy_index=mock_fuzzy,
            vector_store=mock_vector,
            rule_provider=MagicMock(),
            product_provider=mock_product_provider,
            indexer=mock_indexer,
        )

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_execute_found_in_cache(self, mock_parser, text_pipeline, mock_cache):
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

        result = await text_pipeline.execute("Яблуко", "uk")

        mock_cache.get_cached_food.assert_called_once_with("яблуко")
        assert len(result) == 1
        assert result[0].name == "Яблуко"
        assert result[0].amount == 150.0

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_execute_found_in_fuzzy_db(
        self, mock_parser, text_pipeline, mock_fuzzy, mock_product_provider, mock_cache
    ):
        mock_cache.get_cached_food.return_value = None

        mock_fuzzy.search.return_value = 1

        mock_parser.parse_simple_query.return_value = {
            "food_name": "банан",
            "amount": 100.0,
            "unit": "г",
        }
        mock_parser.is_complex_query.return_value = False

        db_product = MagicMock()
        db_product.name = "Банан"
        db_product.brand = None
        db_product.barcode = None
        db_product.calories_per_100g = 89.0
        db_product.protein_per_100g = 1.1
        db_product.fat_per_100g = 0.3
        db_product.carbs_per_100g = 22.8
        db_product.default_weight = 100.0

        mock_product_provider.get_by_id.return_value = db_product

        result = await text_pipeline.execute("банан", "uk")

        assert len(result) == 1
        assert result[0].name == "Банан"
        mock_product_provider.get_by_id.assert_called_once()
        # Кешування після RapidFuzz залишається всередині пайплайну
        mock_cache.set_cached_food.assert_called_once()

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_execute_not_food_error(self, mock_parser, text_pipeline):
        mock_parser.parse_simple_query.side_effect = DomainError("not_food")

        with pytest.raises(RecognitionFailedError) as exc:
            await text_pipeline.execute("Якась нісенітниця", "uk")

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
        mock_indexer,  # ДОДАНО для перевірки
    ):
        mock_parser.parse_simple_query.return_value = {
            "food_name": "піца",
            "amount": 100.0,
            "unit": "г",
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

        result = await text_pipeline.execute("100г піца", "uk")

        assert len(result) == 1
        assert result[0].source == "openai_text"
        mock_analyze_llm.assert_called_once()

        # ВИПРАВЛЕНО: Тепер ми маємо перевірити, чи був викликаний indexer,
        # а не старий прямий виклик кешу.
        # Оскільки indexer викликається через create_task, ми маємо дати event loop'у
        # один такт, щоб він встиг запустити таску.

        await asyncio.sleep(0)
        mock_indexer.index_items.assert_called_once()


# ── ProductIndexer ─────────────────────────────────────────────────────────────


class TestProductIndexer:
    @pytest.mark.asyncio
    @patch(
        "app.core.services.recognition_service.AIService.generate_embedding", new_callable=AsyncMock
    )
    async def test_caches_and_vectorizes_item(self, mock_embedding):
        mock_embedding.return_value = [0.1, 0.2]
        cache = AsyncMock()
        vector_store = AsyncMock()
        indexer = ProductIndexer(cache=cache, vector_store=vector_store)

        item = FoodItemDTO(name="Курка", brand=None, source="ai", amount=100.0, unit="г")
        await indexer.index_items([item])

        cache.set_cached_food.assert_called_once()
        vector_store.save_food_from_dto.assert_called_once()

    @pytest.mark.asyncio
    @patch(
        "app.core.services.recognition_service.AIService.generate_embedding", new_callable=AsyncMock
    )
    async def test_reuses_fallback_embedding_for_single_item(self, mock_embedding):
        cache = AsyncMock()
        vector_store = AsyncMock()
        indexer = ProductIndexer(cache=cache, vector_store=vector_store)

        item = FoodItemDTO(name="Яблуко", brand=None, source="ai", amount=100.0, unit="г")
        await indexer.index_items([item], fallback_embedding=[0.5, 0.6])

        mock_embedding.assert_not_called()
        vector_store.save_food_from_dto.assert_called_once()

    @pytest.mark.asyncio
    @patch(
        "app.core.services.recognition_service.AIService.generate_embedding", new_callable=AsyncMock
    )
    async def test_skips_vector_when_no_embedding(self, mock_embedding):
        mock_embedding.return_value = None
        cache = AsyncMock()
        vector_store = AsyncMock()
        indexer = ProductIndexer(cache=cache, vector_store=vector_store)

        item = FoodItemDTO(name="Банан", brand=None, source="ai", amount=100.0, unit="г")
        await indexer.index_items([item])

        cache.set_cached_food.assert_called_once()
        vector_store.save_food_from_dto.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_empty_name(self):
        cache = AsyncMock()
        vector_store = AsyncMock()
        indexer = ProductIndexer(cache=cache, vector_store=vector_store)

        # Pydantic не дозволяє name="", тому емулюємо через MagicMock
        item = MagicMock()
        item.name = ""
        item.unit = "г"
        await indexer.index_items([item])

        cache.set_cached_food.assert_not_called()
        vector_store.save_food_from_dto.assert_not_called()

    @pytest.mark.asyncio
    @patch(
        "app.core.services.recognition_service.AIService.generate_embedding", new_callable=AsyncMock
    )
    async def test_uses_canonical_amount_for_piece_unit(self, mock_embedding):
        mock_embedding.return_value = [0.1]
        cache = AsyncMock()
        vector_store = AsyncMock()
        indexer = ProductIndexer(cache=cache, vector_store=vector_store)

        item = FoodItemDTO(
            name="Яйце", brand=None, source="ai", amount=3.0, unit="шт", grams_per_unit=60.0
        )
        await indexer.index_items([item])

        cached_item = cache.set_cached_food.call_args[0][1][0]
        assert cached_item.amount == 1.0


# ── TextRecognitionPipeline (непокриті гілки) ──────────────────────────────────


class TestTextRecognitionPipelineExtra:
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
    def text_pipeline(
        self, mock_cache, mock_fuzzy, mock_vector, mock_product_provider, mock_indexer
    ):
        return TextRecognitionPipeline(
            cache=mock_cache,
            fuzzy_index=mock_fuzzy,
            vector_store=mock_vector,
            rule_provider=MagicMock(),
            product_provider=mock_product_provider,
            indexer=mock_indexer,
        )

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_reraises_non_not_food_domain_error(self, mock_parser, text_pipeline):
        mock_parser.parse_simple_query.side_effect = DomainError("other_error")

        with pytest.raises(DomainError) as exc:
            await text_pipeline.execute("щось", "uk")
        assert str(exc.value) == "other_error"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    async def test_empty_cache_result_raises_recognition_failed(
        self, mock_parser, text_pipeline, mock_cache
    ):
        mock_parser.parse_simple_query.return_value = {
            "food_name": "тест",
            "amount": 100.0,
            "unit": "г",
        }
        mock_parser.is_complex_query.return_value = False
        mock_cache.get_cached_food.return_value = []

        with pytest.raises(RecognitionFailedError):
            await text_pipeline.execute("тест", "uk")

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.AIService")
    async def test_vector_hit_applies_parsed_amounts(
        self, mock_ai_service, mock_parser, text_pipeline, mock_cache, mock_fuzzy, mock_vector
    ):
        mock_parser.parse_simple_query.return_value = {
            "food_name": "рис",
            "amount": 200.0,
            "unit": "г",
        }
        mock_parser.is_complex_query.return_value = False
        mock_cache.get_cached_food.return_value = None
        mock_fuzzy.search.return_value = None
        mock_ai_service.generate_embedding = AsyncMock(return_value=[0.1, 0.2])

        vector_item = FoodItemDTO(
            name="рис", brand=None, source="vector_db", amount=100.0, unit="г"
        )
        mock_vector.search_food.return_value = vector_item

        result = await text_pipeline.execute("рис", "uk")

        assert len(result) == 1
        assert result[0].amount == 200.0
        mock_cache.set_cached_food.assert_called_once()

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.AIService")
    @patch("app.core.services.recognition_service.analyze_food_text")
    async def test_simple_query_sets_negative_cache_on_llm_miss(
        self,
        mock_analyze_llm,
        mock_ai_service,
        mock_parser,
        text_pipeline,
        mock_cache,
        mock_fuzzy,
        mock_vector,
    ):
        mock_parser.parse_simple_query.return_value = {
            "food_name": "тест",
            "amount": 100.0,
            "unit": "г",
        }
        mock_parser.is_complex_query.return_value = False
        mock_cache.get_cached_food.return_value = None
        mock_fuzzy.search.return_value = None
        mock_ai_service.generate_embedding = AsyncMock(return_value=[0.1])
        mock_vector.search_food.return_value = None
        mock_analyze_llm.return_value = None

        with pytest.raises(RecognitionFailedError):
            await text_pipeline.execute("тест", "uk")

        mock_cache.set_cached_food.assert_called_once_with("тест", [], is_negative=True)

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.FoodParserPipeline")
    @patch("app.core.services.recognition_service.analyze_food_text")
    async def test_complex_query_skips_negative_cache(
        self, mock_analyze_llm, mock_parser, text_pipeline, mock_cache
    ):
        mock_parser.parse_simple_query.return_value = None
        mock_parser.is_complex_query.return_value = True
        mock_analyze_llm.return_value = None

        with pytest.raises(RecognitionFailedError):
            await text_pipeline.execute("м'ясо з картоплею", "uk")

        mock_cache.set_cached_food.assert_not_called()


# ── ImageRecognitionPipeline (непокриті гілки) ────────────────────────────────


class TestImageRecognitionPipelineExtra:
    @pytest.fixture
    def mock_external_client(self):
        return AsyncMock()

    @pytest.fixture
    def image_pipeline(self, mock_external_client, mock_product_provider, mock_indexer):
        return ImageRecognitionPipeline(
            external_client=mock_external_client,
            product_provider=mock_product_provider,
            rule_provider=MagicMock(),
            indexer=mock_indexer,
        )

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    @patch("app.core.services.recognition_service.analyze_food_image")
    async def test_barcode_found_but_vision_fails_raises_barcode_not_found(
        self,
        mock_analyze_image,
        mock_to_thread,
        image_pipeline,
        mock_product_provider,
        mock_external_client,
    ):
        mock_to_thread.return_value = "  1234567  "
        mock_product_provider.get_by_barcode.return_value = None
        mock_external_client.fetch_product.return_value = None
        mock_analyze_image.return_value = None

        with pytest.raises(RecognitionFailedError) as exc:
            await image_pipeline.execute(b"img", "uk")
        assert str(exc.value) == "barcode_not_found"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    @patch("app.core.services.recognition_service.analyze_food_image")
    async def test_no_barcode_and_vision_fails_raises_vision_failed(
        self, mock_analyze_image, mock_to_thread, image_pipeline
    ):
        mock_to_thread.return_value = None
        mock_analyze_image.return_value = None

        with pytest.raises(RecognitionFailedError) as exc:
            await image_pipeline.execute(b"img", "uk")
        assert str(exc.value) == "vision-recognition-failed"


class TestImageRecognitionPipeline:
    @pytest.fixture
    def mock_external_client(self):
        return AsyncMock()

    @pytest.fixture
    def image_pipeline(self, mock_external_client, mock_product_provider, mock_indexer):
        # ВИПРАВЛЕНО: Додано передачу indexer
        return ImageRecognitionPipeline(
            external_client=mock_external_client,
            product_provider=mock_product_provider,
            rule_provider=MagicMock(),
            indexer=mock_indexer,
        )

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    async def test_execute_barcode_in_local_db(
        self, mock_to_thread, image_pipeline, mock_product_provider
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

        mock_product_provider.get_by_barcode.return_value = local_product

        result = await image_pipeline.execute(b"fake_bytes", "uk")

        assert result.barcode_found is True
        assert result.barcode == "123456789"
        assert result.product.name == "Кола"

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    async def test_execute_barcode_in_off(
        self,
        mock_to_thread,
        image_pipeline,
        mock_external_client,
        mock_product_provider,
    ):
        mock_to_thread.return_value = "987654321"

        mock_product_provider.get_by_barcode.return_value = None

        mock_external_client.fetch_product.return_value = FoodItemDTO(
            name="Снікерс",
            brand="Mars",
            calories_per_100g=500.0,
            protein_per_100g=0.0,
            fat_per_100g=0.0,
            carbs_per_100g=0.0,
            source="openfoodfacts",
        )

        result = await image_pipeline.execute(b"fake_bytes", "uk")

        assert result.barcode_found is True
        assert result.product.name == "Снікерс"
        assert result.product.calories_per_100g == 500.0

    @pytest.mark.asyncio
    @patch("app.core.services.recognition_service.asyncio.to_thread")
    @patch("app.core.services.recognition_service.analyze_food_image")
    async def test_execute_vision_ai_fallback(
        self, mock_analyze_image, mock_to_thread, image_pipeline, mock_indexer
    ):
        mock_to_thread.return_value = None

        vision_item = FoodItemDTO(name="Салат", brand=None, source="openai_vision", amount=200.0)
        mock_analyze_image.return_value = [vision_item]

        result = await image_pipeline.execute(b"fake_bytes", "uk")

        assert result.barcode_found is False
        assert len(result.items) == 1
        assert result.items[0].name == "Салат"

        # ВИПРАВЛЕНО: Перевіряємо, що фонове індексування було відстріляне

        await asyncio.sleep(0)
        mock_indexer.index_items.assert_called_once()
