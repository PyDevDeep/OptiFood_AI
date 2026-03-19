import asyncio

from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.services.ai_service import AIService
from app.core.skills.barcode import detect_barcode
from app.core.skills.dto_builder import FoodItemMapper
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex
from app.infrastructure.cache.redis_client import FoodCache
from app.infrastructure.database.vector_store import VectorStore
from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient
from app.schemas.food import FoodItemDTO


class TextRecognitionPipeline:
    """Ланцюг обробки текстових запитів: Parser -> Cache -> DB Fuzzy -> Vector DB -> LLM"""

    @classmethod
    async def execute(cls, uow, text: str, user_language: str) -> list[FoodItemDTO]:
        try:
            parsed_data = FoodParserPipeline.parse_simple_query(
                text, locale=user_language
            )
        except DomainError as e:
            if str(e) == "not_food":
                raise RecognitionFailedError("recognition_failed")
            raise e

        search_query = (
            parsed_data["food_name"]
            if parsed_data
            else normalizer.normalize(text, locale=user_language)
        )
        is_complex = FoodParserPipeline.is_complex_query(text)

        items = None
        embedding = None

        if not is_complex:
            # 1. Швидкий кеш (L1)
            cached_result = await FoodCache.get_cached_food(search_query)
            if cached_result is not None:
                if len(cached_result) == 0:
                    raise RecognitionFailedError("recognition_failed")
                FoodItemMapper.apply_parsed_amounts(cached_result, parsed_data)
                return cached_result

            # 2. Локальна БД (Fuzzy Search)
            fuzzy_match_id = FuzzyProductIndex.search(search_query)
            if fuzzy_match_id:
                db_product = await uow.products.get_product_by_id(fuzzy_match_id)
                if db_product:
                    items = [
                        FoodItemMapper.convert_db_product_to_item(
                            db_product, parsed_data
                        )
                    ]
                    base_item = FoodItemMapper.convert_db_product_to_item(
                        db_product, None
                    )
                    await FoodCache.set_cached_food(search_query, [base_item])
                    return items

            # 3. Векторний пошук (Pinecone)
            embedding = await AIService.generate_embedding(search_query)
            if embedding:
                vector_result = await VectorStore.search_food(embedding)
                if vector_result:
                    items = [
                        FoodItemMapper.convert_vector_to_item(
                            vector_result, parsed_data
                        )
                    ]
                    base_item = FoodItemMapper.convert_vector_to_item(
                        vector_result, None
                    )
                    await FoodCache.set_cached_food(search_query, [base_item])
                    return items

        # 4. LLM Fallback (Остання надія)
        items = await analyze_food_text(text, user_language=user_language)
        if not items:
            if not is_complex:
                await FoodCache.set_cached_food(search_query, [], is_negative=True)
            raise RecognitionFailedError("recognition_failed")

        # 5. Фонове індексування нового продукту
        await cls._index_new_items(items, embedding)

        return items

    @classmethod
    async def _index_new_items(
        cls, items: list[FoodItemDTO], fallback_embedding: list[float] | None
    ):
        """Індексує нові знахідки для майбутніх пошуків."""

        async def process_single_item(item_data: FoodItemDTO):
            clean_name = item_data.name.lower()
            if not clean_name:
                return
            await FoodCache.set_cached_food(clean_name, [item_data])
            item_emb = (
                fallback_embedding
                if fallback_embedding and len(items) == 1
                else await AIService.generate_embedding(clean_name)
            )
            if item_emb:
                await VectorStore.save_food_from_dto(clean_name, item_emb, item_data)

        await asyncio.gather(*(process_single_item(item) for item in items))


class ImageRecognitionPipeline:
    """Ланцюг обробки зображень: Barcode -> Local DB -> OpenFoodFacts -> Vision AI"""

    @classmethod
    async def execute(cls, uow, image_bytes: bytes, user_language: str) -> dict:
        # 1. Розпізнавання штрих-коду (ВИПРАВЛЕНО: asyncio.to_thread усуває блокування Event Loop)
        raw_barcode = await asyncio.to_thread(detect_barcode, image_bytes)
        barcode = raw_barcode.strip() if raw_barcode else None

        if barcode:
            # 2. Пошук у локальній БД
            local_product = await uow.products.get_real_product_by_barcode(barcode)
            if local_product:
                item_dto = FoodItemMapper.convert_db_product_to_item(
                    local_product, None
                )
                return {"barcode_found": True, "barcode": barcode, "product": item_dto}

            # 3. Пошук в Open Food Facts
            product_info = await OpenFoodFactsClient.fetch_raw_product(barcode)
            if product_info:
                clean_product_dto = FoodItemMapper.map_openfoodfacts_data(
                    barcode, product_info
                )
                return {
                    "barcode_found": True,
                    "barcode": barcode,
                    "product": clean_product_dto,
                }

        # 4. Vision AI Fallback (Аналіз самої страви)
        items = await analyze_food_image(image_bytes, user_language)
        if not items:
            raise RecognitionFailedError("vision_recognition_failed")

        return {"barcode_found": False, "items": items}
