import asyncio
from typing import Optional

from app.core.constants import STANDARD_METRIC_UNITS
from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.ports.food_search import (
    IExternalFoodClient,
    IFoodCache,
    IFuzzyIndex,
    IProductProvider,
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
from app.schemas.food import FoodItemDTO, OrchestratorResult


class ProductIndexer:
    """Isolated L5 service responsible for background caching and vectorization of new products."""

    def __init__(self, cache: IFoodCache, vector_store: IVectorStore) -> None:
        self.cache = cache
        self.vector_store = vector_store

    async def index_items(
        self, items: list[FoodItemDTO], fallback_embedding: Optional[list[float]] = None
    ) -> None:
        """Cache and vectorize each item; run all items concurrently."""

        async def process_single_item(item_data: FoodItemDTO) -> None:
            clean_name = item_data.name.lower()
            if not clean_name:
                return

            canonical_amount = (
                100.0 if item_data.unit.lower() in STANDARD_METRIC_UNITS else 1.0
            )
            base_for_cache = item_data.model_copy(update={"amount": canonical_amount})

            await self.cache.set_cached_food(clean_name, [base_for_cache])

            # Reuse the fallback embedding for single-item results; generate otherwise
            item_emb: Optional[list[float]] = (
                fallback_embedding
                if fallback_embedding and len(items) == 1
                else await AIService.generate_embedding(clean_name)
            )

            if item_emb:
                await self.vector_store.save_food_from_dto(
                    clean_name, item_emb, base_for_cache
                )

        await asyncio.gather(*(process_single_item(item) for item in items))


class TextRecognitionPipeline:
    """Multi-level text recognition pipeline: cache → fuzzy → vector → LLM."""

    def __init__(
        self,
        cache: IFoodCache,
        fuzzy_index: IFuzzyIndex,
        vector_store: IVectorStore,
        rule_provider: IParsingRuleProvider,
        product_provider: IProductProvider,
        indexer: ProductIndexer,
    ) -> None:
        self.cache = cache
        self.fuzzy_index = fuzzy_index
        self.vector_store = vector_store
        self.rule_provider = rule_provider
        self.product_provider = product_provider
        self.indexer = indexer

    async def execute(self, text: str, user_language: str) -> list[FoodItemDTO]:
        """Run the full recognition pipeline and return a list of food items."""
        rules = self.rule_provider.get_rules(user_language)
        vowels: str = rules.get("vowels", "")
        min_len: int = rules.get("min_food_name_length", 2)

        try:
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
        items: Optional[list[FoodItemDTO]] = None
        embedding: Optional[list[float]] = None

        if not is_complex:
            # L1 — Redis Cache
            cached_result = await self.cache.get_cached_food(search_query)
            if cached_result is not None:
                if len(cached_result) == 0:
                    raise RecognitionFailedError("recognition-failed")
                FoodItemMapper.apply_parsed_amounts(cached_result, parsed_data)
                return cached_result

            # L2 — Fuzzy Local DB
            fuzzy_match_id = self.fuzzy_index.search(search_query)
            if fuzzy_match_id:
                db_product = await self.product_provider.get_by_id(fuzzy_match_id)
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

            # L3 — Vector DB / Pinecone (skip for multi-word queries — likely brand names)
            embedding = await AIService.generate_embedding(search_query)
            if embedding and len(search_query.split()) == 1:
                clean_vector_dto = await self.vector_store.search_food(embedding)
                if clean_vector_dto:
                    # Cache the canonical form (Pinecone DTO already has correct amount/unit/grams_per_unit)
                    await self.cache.set_cached_food(search_query, [clean_vector_dto])
                    # Return a copy with user's actual portion applied from parsed_data
                    items = [clean_vector_dto.model_copy(deep=True)]
                    FoodItemMapper.apply_parsed_amounts(items, parsed_data)
                    return items

        # L4 — LLM Fallback
        items = await analyze_food_text(
            text, user_language=user_language, vowels=vowels, min_name_length=min_len
        )
        if not items:
            if not is_complex:
                await self.cache.set_cached_food(search_query, [], is_negative=True)
            raise RecognitionFailedError("recognition-failed")

        FoodItemMapper.apply_parsed_amounts(items, parsed_data)

        # Fire-and-forget: pipeline does not wait for Pinecone indexing
        asyncio.create_task(self.indexer.index_items(items, embedding))

        return items


class ImageRecognitionPipeline:
    """Image recognition pipeline: barcode scan → external API → vision LLM."""

    def __init__(
        self,
        external_client: IExternalFoodClient,
        product_provider: IProductProvider,
        rule_provider: IParsingRuleProvider,
        indexer: ProductIndexer,
    ) -> None:
        self.external_client = external_client
        self.product_provider = product_provider
        self.rule_provider = rule_provider
        self.indexer = indexer

    async def execute(self, image_bytes: bytes, user_language: str) -> OrchestratorResult:
        """Run barcode detection then vision LLM fallback; return an OrchestratorResult."""

        rules = self.rule_provider.get_rules(user_language)
        vowels: str = rules.get("vowels", "")
        min_len: int = rules.get("min_food_name_length", 2)

        raw_barcode = await asyncio.to_thread(detect_barcode, image_bytes)
        barcode: Optional[str] = raw_barcode.strip() if raw_barcode else None

        if barcode:
            local_product = await self.product_provider.get_by_barcode(barcode)
            if local_product:
                # Explicit source to avoid polluting logs with "rapidfuzz_db"
                item_dto = FoodItemMapper.convert_db_product_to_item(
                    local_product, None, source="ai"
                )
                return OrchestratorResult(
                    barcode_found=True, barcode=barcode, product=item_dto
                )

            clean_product_dto = await self.external_client.fetch_product(barcode)
            if clean_product_dto:
                return OrchestratorResult(
                    barcode_found=True, barcode=barcode, product=clean_product_dto
                )

        items = await analyze_food_image(
            image_bytes,
            user_language=user_language,
            vowels=vowels,
            min_name_length=min_len,
        )

        if not items:
            if barcode:
                raise RecognitionFailedError("barcode_not_found")
            raise RecognitionFailedError("vision-recognition-failed")

        asyncio.create_task(self.indexer.index_items(items))

        return OrchestratorResult(barcode_found=False, barcode=barcode, items=items)
