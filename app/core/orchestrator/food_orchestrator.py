from app.config import settings
from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    TextRecognitionPipeline,
)
from app.schemas.food import OrchestratorResult


class FoodOrchestrator:
    """
    Чистий фасад з ін'єкцією залежностей.

    process_text_log більше не приймає uow — TextRecognitionPipeline
    самостійно керує DB-доступом через IProductProvider.

    process_image_log зберігає uow — ImageRecognitionPipeline потребує
    його для barcode-lookup у локальній БД в рамках основного flow.
    """

    def __init__(
        self,
        text_pipeline: TextRecognitionPipeline,
        image_pipeline: ImageRecognitionPipeline,
    ):
        self.text_pipeline = text_pipeline
        self.image_pipeline = image_pipeline

    async def process_text_log(
        self, text: str, user_language: str = settings.DEFAULT_LOCALE
    ) -> OrchestratorResult:
        items = await self.text_pipeline.execute(text, user_language)
        return OrchestratorResult(items=items)

    async def process_image_log(
        self, image_bytes: bytes, user_language: str
    ) -> OrchestratorResult:
        return await self.image_pipeline.execute(image_bytes, user_language)
