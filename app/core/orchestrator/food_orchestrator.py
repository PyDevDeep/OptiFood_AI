import asyncio

from app.core.exceptions import DomainError, RecognitionFailedError
from app.core.services.ai_service import AIService
from app.core.skills.barcode import detect_barcode
from app.core.skills.dto_builder import FoodItemMapper
from app.core.skills.nutrition_calc import analyze_food_text
from app.core.skills.ocr import analyze_food_image
from app.core.skills.openfoodfacts import fetch_from_openfoodfacts
from app.core.skills.pre_parser import FoodParserPipeline
from app.core.skills.text_normalizer import normalizer
from app.core.skills.voice import transcribe_voice
from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex
from app.infrastructure.cache.redis_client import FoodCache
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.uow import UnitOfWork
from app.infrastructure.database.vector_store import VectorStore
from app.schemas.food import FoodItemDTO


class FoodOrchestrator:
    """
    Чистий пайплайн розпізнавання (Regex -> Cache -> Fuzzy -> Vector DB -> LLM).
    Жодних AsyncSession та баз даних. Відповідає ЛИШЕ за ідентифікацію їжі.
    """

    @classmethod
    async def process_text_log(cls, text: str, user_language: str = "uk") -> dict:
        # 1. Делегування парсингу та перехоплення сміття
        try:
            parsed_data = FoodParserPipeline.parse_simple_query(
                text, locale=user_language
            )
        except DomainError as e:
            if str(e) == "not_food":
                # Миттєво перериваємо пайплайн і віддаємо команду боту відповісти "Не розпізнано"
                raise RecognitionFailedError("recognition_failed")
            raise e

        # Очищено від сміттєвих коментарів. Нормалізатор сам робить lower() та split().
        search_query = (
            parsed_data["food_name"]
            if parsed_data
            # else normalizer.normalize(text.lower().strip(), locale=user_language) потрібно перенести пока закоментував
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
                # LEVEL 1.2: Rapidfuzz In-Memory Кеш (Нечіткий збіг)
                fuzzy_match_id = FuzzyProductIndex.search(search_query)

                if fuzzy_match_id:
                    # Якщо знайшли ID у словнику, дістаємо повний об'єкт із БД
                    async with UnitOfWork(AsyncSessionLocal) as uow:
                        db_product = await uow.meals.get_product_by_id(fuzzy_match_id)

                        if db_product:
                            # Перетворюємо SQLAlchemy модель на DTO з розрахунком ваги
                            item = FoodItemMapper.convert_db_product_to_item(
                                db_product, parsed_data
                            )
                            items = [item]

                            # Кешуємо знахідку в Redis для майбутніх ТОЧНИХ збігів
                            base_item = FoodItemMapper.convert_db_product_to_item(
                                db_product, None
                            )
                            await FoodCache.set_cached_food(search_query, [base_item])

                # LEVEL 2: Pinecone Vector DB (Якщо не знайшов ні Redis, ні Rapidfuzz)
                if not items:
                    embedding = await AIService.generate_embedding(search_query)
                    if embedding:
                        vector_result = await VectorStore.search_food(embedding)
                        if vector_result:
                            item = FoodItemMapper.convert_vector_to_item(
                                vector_result, parsed_data
                            )
                            items = [item]

                            # ДОДАНО: Зберігаємо знахідку з Pinecone у Level 1 Cache
                            # Оскільки Pinecone повертає DTO для конкретної ваги з parsed_data,
                            # кешуємо базовий DTO (на 100г/1шт), щоб кеш був універсальним.
                            base_item = FoodItemMapper.convert_vector_to_item(
                                vector_result, None
                            )
                            await FoodCache.set_cached_food(search_query, [base_item])

        if items is None:
            # Виклик LLM (для складних або невідомих простих)
            items = await analyze_food_text(text, user_language=user_language)

            if not items:
                if not is_complex:
                    await FoodCache.set_cached_food(search_query, [], is_negative=True)
                raise RecognitionFailedError("recognition_failed")

            # Внутрішня функція для ізоляції I/O одного продукту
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

            # Конкурентний запуск усіх I/O операцій одночасно
            await asyncio.gather(*(process_single_item(item) for item in items))

        return {"items": items}

    @classmethod
    async def process_voice_log(cls, voice_bytes: bytes, user_language: str) -> dict:
        transcribed_text = await transcribe_voice(voice_bytes, user_language)
        if not transcribed_text:
            raise RecognitionFailedError("transcription_failed")

        result = await cls.process_text_log(transcribed_text, user_language)

        # Імутабельне розпакування замість прямої мутації
        return {**result, "transcribed_text": transcribed_text}

    @classmethod
    async def process_image_log(cls, image_bytes: bytes, user_language: str) -> dict:
        # LEVEL 0: Швидкий пошук штрих-коду та його санітизація
        raw_barcode = detect_barcode(image_bytes)
        barcode = raw_barcode.strip() if raw_barcode else None

        if barcode:
            # LEVEL 0.5: Local Database (Надшвидкий кеш)
            async with UnitOfWork(AsyncSessionLocal) as uow:
                local_product = await uow.meals.get_real_product_by_barcode(barcode)
                if local_product:
                    # Конвертуємо модель бази в DTO (parsed_data=None, бо це прямий скан)
                    item_dto = FoodItemMapper.convert_db_product_to_item(
                        local_product, None
                    )
                    return {
                        "barcode_found": True,
                        "barcode": barcode,
                        "product": item_dto,
                    }

            # LEVEL 1: External API (OpenFoodFacts) - йдемо туди ТІЛЬКИ якщо немає в локальній БД
            product_info = await fetch_from_openfoodfacts(barcode)
            if product_info:
                return {
                    "barcode_found": True,
                    "barcode": barcode,
                    "product": product_info,
                }

        # LEVEL 2: AI Vision (якщо штрих-коду немає або API не знайшло/відвалилось)
        items = await analyze_food_image(image_bytes, user_language)
        if not items:
            raise RecognitionFailedError("vision_recognition_failed")

        return {"barcode_found": False, "items": items}
