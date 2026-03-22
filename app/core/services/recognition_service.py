import asyncio

from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.ports.food_search import (
    IExternalFoodClient,
    IFoodCache,
    IFuzzyIndex,
    IVectorStore,
)
from app.core.ports.parsing import IParsingRuleProvider
from app.core.services.ai_service import AIService
from app.core.skills.barcode import detect_barcode
from app.core.skills.dto_builder import FoodItemMapper
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.schemas.food import FoodItemDTO


class TextRecognitionPipeline:
    def __init__(
        self,
        cache: IFoodCache,
        fuzzy_index: IFuzzyIndex,
        vector_store: IVectorStore,
        rule_provider: IParsingRuleProvider,
    ):
        self.cache = cache
        self.fuzzy_index = fuzzy_index
        self.vector_store = vector_store
        self.rule_provider = rule_provider

    async def execute(self, uow, text: str, user_language: str) -> list[FoodItemDTO]:
        # Отримуємо правила через порт
        rules = self.rule_provider.get_rules(user_language)

        try:
            # Передаємо правила в доменний сервіс
            parsed_data = FoodParserPipeline.parse_simple_query(
                text, locale=user_language, rules=rules
            )
        except DomainError as e:
            if str(e) == "not_food":
                raise RecognitionFailedError("recognition-failed")
            raise e

        search_query = (
            parsed_data["food_name"]
            if parsed_data
            else normalizer.normalize(text, locale=user_language)
        )
        is_complex = FoodParserPipeline.is_complex_query(
            text, user_language, rules=rules
        )
        items, embedding = None, None

        if not is_complex:
            # 1. Швидкий кеш (L1) через інтерфейс
            cached_result = await self.cache.get_cached_food(search_query)
            if cached_result is not None:
                if len(cached_result) == 0:
                    raise RecognitionFailedError("recognition-failed")
                FoodItemMapper.apply_parsed_amounts(cached_result, parsed_data)
                return cached_result

            # 2. Локальна БД (Fuzzy Search) через інтерфейс
            fuzzy_match_id = self.fuzzy_index.search(search_query)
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
                    await self.cache.set_cached_food(search_query, [base_item])
                    return items

            # 3. Векторний пошук через інтерфейс
        embedding = await AIService.generate_embedding(search_query)
        if embedding:
            # Використовуємо правильну змінну embedding
            clean_vector_dto = await self.vector_store.search_food(embedding)

            if clean_vector_dto:
                # Векторна БД повернула готовий DTO. Ніяких конвертерів.
                # Пакуємо в список, кешуємо і повертаємо
                items = [clean_vector_dto]
                await self.cache.set_cached_food(search_query, items)
                return items

        # 4. LLM Fallback
        items = await analyze_food_text(text, user_language=user_language)
        if not items:
            if not is_complex:
                await self.cache.set_cached_food(search_query, [], is_negative=True)
            raise RecognitionFailedError("recognition-failed")

        await self._index_new_items(items, embedding)
        return items

    async def _index_new_items(
        self, items: list[FoodItemDTO], fallback_embedding: list[float] | None
    ):
        async def process_single_item(item_data: FoodItemDTO):
            clean_name = item_data.name.lower()
            if not clean_name:
                return
            await self.cache.set_cached_food(clean_name, [item_data])
            item_emb = (
                fallback_embedding
                if fallback_embedding and len(items) == 1
                else await AIService.generate_embedding(clean_name)
            )
            if item_emb:
                await self.vector_store.save_food_from_dto(
                    clean_name, item_emb, item_data
                )

        await asyncio.gather(*(process_single_item(item) for item in items))


class ImageRecognitionPipeline:
    def __init__(self, external_client: IExternalFoodClient):
        self.external_client = external_client

    # Повертаємо типізований OrchestratorResult замість сирого dict
    async def execute(self, uow, image_bytes: bytes, user_language: str):
        from app.schemas.food import OrchestratorResult  # Локально або глобально

        raw_barcode = await asyncio.to_thread(detect_barcode, image_bytes)
        barcode = raw_barcode.strip() if raw_barcode else None

        if barcode:
            local_product = await uow.products.get_real_product_by_barcode(barcode)
            if local_product:
                item_dto = FoodItemMapper.convert_db_product_to_item(
                    local_product, None
                )
                return OrchestratorResult(
                    barcode_found=True, barcode=barcode, product=item_dto
                )

            # Домен просто викликає порт і отримує готовий DTO
            clean_product_dto = await self.external_client.fetch_product(barcode)
            if clean_product_dto:
                return OrchestratorResult(
                    barcode_found=True, barcode=barcode, product=clean_product_dto
                )

        items = await analyze_food_image(image_bytes, user_language)
        if not items:
            # Якщо штрих-код був на фото, але OFF його не знає, а Vision AI не бачить їжу
            if barcode:
                raise RecognitionFailedError("barcode_not_found")
            raise RecognitionFailedError("vision_recognition-failed")

        return OrchestratorResult(barcode_found=False, barcode=barcode, items=items)
