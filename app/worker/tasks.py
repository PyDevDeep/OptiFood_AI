import logging

from app.config import settings
from app.core.exceptions import DomainError
from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.core.services.media_service import MediaService
from app.core.services.nutrition_service import NutritionService
from app.infrastructure.database.uow import UnitOfWork
from app.worker.broker import broker

logger = logging.getLogger(__name__)

# ==========================================
# АСИНХРОННЕ ЯДРО ТАСОК
# ==========================================


@broker.task(task_name="process_food_text_task")
async def process_food_text_task(
    text: str, user_telegram_id: int, user_language: str
) -> dict:
    try:
        # 1. Оркестратор повертає СЛОВНИК {"items": [...]}
        orchestrator_result = await FoodOrchestrator.process_text_log(
            text, user_language
        )

        # 2. РОЗПАКУВАННЯ: Витягуємо список перед передачею в сервіс
        items_list = orchestrator_result.get("items", [])

        async with UnitOfWork() as uow:
            # 3. Передаємо саме items_list (list), а не orchestrator_result (dict)
            return await NutritionService.process_and_save_meal(
                user_telegram_id, items_list, uow
            )

    except DomainError as e:
        logger.warning(f"Business error in text task: {e}")
        return {"status": "error", "message": str(e)}
    # Системні помилки (БД впала, OpenAI лежить) летять вище, щоб TaskIQ зробив Retry.


@broker.task(task_name="process_food_voice_task")
async def process_food_voice_task(
    file_path: str, user_telegram_id: int, user_language: str
) -> dict:
    try:
        voice_bytes = await MediaService.get_file_bytes(file_path)

        # Повертає {"items": [...], "transcribed_text": "..."}
        voice_result = await FoodOrchestrator.process_voice_log(
            voice_bytes, user_language
        )

        items_list = voice_result.get("items", [])
        transcribed_text = voice_result.get("transcribed_text", "")

        async with UnitOfWork() as uow:
            result = await NutritionService.process_and_save_meal(
                user_telegram_id, items_list, uow
            )

        # Гарантуємо, що result - це словник, перш ніж мутувати його
        if isinstance(result, dict):
            result["transcribed_text"] = transcribed_text
            result["source"] = "voice"
        return result

    except DomainError as e:
        logger.warning(f"Business error in voice task: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        MediaService.delete_file(file_path)


@broker.task(task_name="process_food_image_task")
async def process_food_image_task(
    file_path: str, user_telegram_id: int, user_language: str
) -> dict:
    try:
        image_bytes = await MediaService.get_file_bytes(file_path)

        # Отримуємо новий контракт
        vision_result = await FoodOrchestrator.process_image_log(
            image_bytes, user_language
        )

        # Обробка fast-track для штрих-коду за новим контрактом
        if vision_result.get("barcode_found"):
            # Відновлюємо контракт для Telegram-хендлера
            return {"status": "barcode_found", "product": vision_result.get("product")}

        items = vision_result.get("items", [])

        # Використовуємо UnitOfWork, який ми узгодили раніше
        async with UnitOfWork() as uow:
            result = await NutritionService.process_and_save_meal(
                user_telegram_id, items, uow
            )
        if isinstance(result, dict):
            result["source"] = "image"
        return result

    except DomainError as e:
        logger.warning(f"Business error in image task: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        MediaService.delete_file(file_path)
