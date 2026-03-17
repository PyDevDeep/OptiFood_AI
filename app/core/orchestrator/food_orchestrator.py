import asyncio

from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.services.ai_service import AIService
from app.core.skills.barcode import detect_barcode
from app.core.skills.dto_builder import FoodItemMapper
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex
from app.infrastructure.cache.redis_client import FoodCache
from app.infrastructure.database.vector_store import VectorStore
from app.schemas.food import FoodItemDTO


class FoodOrchestrator:
    """
    Чистий пайплайн розпізнавання (Regex -> Cache -> Fuzzy -> Vector DB -> LLM).
    Жодних AsyncSession та баз даних. Відповідає ЛИШЕ за ідентифікацію їжі.
    """

    @classmethod
    async def process_text_log(cls, uow, text: str, user_language: str = "uk") -> dict:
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
            cached_result = await FoodCache.get_cached_food(search_query)

            if cached_result is not None:
                if len(cached_result) == 0:
                    raise RecognitionFailedError("recognition_failed")
                items = cached_result
                FoodItemMapper.apply_parsed_amounts(items, parsed_data)
            else:
                fuzzy_match_id = FuzzyProductIndex.search(search_query)

                if fuzzy_match_id:
                    # Використовуємо інжектований uow та новий ProductRepository
                    db_product = await uow.products.get_product_by_id(fuzzy_match_id)

                    if db_product:
                        item = FoodItemMapper.convert_db_product_to_item(
                            db_product, parsed_data
                        )
                        items = [item]
                        base_item = FoodItemMapper.convert_db_product_to_item(
                            db_product, None
                        )
                        await FoodCache.set_cached_food(search_query, [base_item])

                if not items:
                    embedding = await AIService.generate_embedding(search_query)
                    if embedding:
                        vector_result = await VectorStore.search_food(embedding)
                        if vector_result:
                            item = FoodItemMapper.convert_vector_to_item(
                                vector_result, parsed_data
                            )
                            items = [item]
                            base_item = FoodItemMapper.convert_vector_to_item(
                                vector_result, None
                            )
                            await FoodCache.set_cached_food(search_query, [base_item])

        if items is None:
            items = await analyze_food_text(text, user_language=user_language)

            if not items:
                if not is_complex:
                    await FoodCache.set_cached_food(search_query, [], is_negative=True)
                raise RecognitionFailedError("recognition_failed")

            async def process_single_item(item_data: FoodItemDTO):
                clean_name = item_data.name.lower()
                if not clean_name:
                    return
                await FoodCache.set_cached_food(clean_name, [item_data])
                item_emb = (
                    embedding
                    if embedding and len(items) == 1
                    else await AIService.generate_embedding(clean_name)
                )
                if item_emb:
                    await VectorStore.save_food_from_dto(
                        clean_name, item_emb, item_data
                    )

            await asyncio.gather(*(process_single_item(item) for item in items))

        return {"items": items}

    @classmethod
    async def process_voice_log(
        cls, uow, voice_bytes: bytes, user_language: str
    ) -> dict:
        transcribed_text = await transcribe_voice(voice_bytes, user_language)
        if not transcribed_text:
            raise RecognitionFailedError("transcription_failed")

        result = await cls.process_text_log(uow, transcribed_text, user_language)
        return {**result, "transcribed_text": transcribed_text}

    @classmethod
    async def process_image_log(
        cls, uow, image_bytes: bytes, user_language: str
    ) -> dict:
        from app.core.skills.dto_builder import FoodItemMapper
        from app.infrastructure.external_api.openfoodfacts_client import (
            OpenFoodFactsClient,
        )
        from app.schemas.food import FoodItemDTO

        raw_barcode = detect_barcode(image_bytes)
        barcode = raw_barcode.strip() if raw_barcode else None

        if barcode:
            # 1. Шукаємо в локальній БД
            local_product = await uow.products.get_real_product_by_barcode(barcode)
            if local_product:
                item_dto: FoodItemDTO = FoodItemMapper.convert_db_product_to_item(
                    local_product, None
                )
                return {
                    "barcode_found": True,
                    "barcode": barcode,
                    "product": item_dto,
                }

            # 2. Шукаємо в Open Food Facts
            product_info: dict | None = await OpenFoodFactsClient.fetch_raw_product(
                barcode
            )

            # Оскільки клієнт повертає data.get("product", {}),
            # якщо словник не пустий - товар знайдено.
            if product_info:
                clean_product_dto: FoodItemDTO = FoodItemMapper.map_openfoodfacts_data(
                    barcode, product_info
                )
                return {
                    "barcode_found": True,
                    "barcode": barcode,
                    "product": clean_product_dto,
                }

        # 3. Vision AI (якщо баркод не знайдено)
        items = await analyze_food_image(image_bytes, user_language)
        if not items:
            from app.core.exceptions import RecognitionFailedError

            raise RecognitionFailedError("vision_recognition_failed")

        return {"barcode_found": False, "items": items}
