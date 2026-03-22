from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    TextRecognitionPipeline,
)
from app.schemas.food import OrchestratorResult
from app.config import settings


class FoodOrchestrator:
    """
    Чистий фасад з ін'єкцією залежностей.
    """

    def __init__(
        self,
        text_pipeline: TextRecognitionPipeline,
        image_pipeline: ImageRecognitionPipeline,
    ):
        self.text_pipeline = text_pipeline
        self.image_pipeline = image_pipeline

    async def process_text_log(
        self, uow, text: str, user_language: str = settings.DEFAULT_LOCALE
    ) -> OrchestratorResult:
        items = await self.text_pipeline.execute(uow, text, user_language)
        return OrchestratorResult(items=items)

    async def process_image_log(
        self, uow, image_bytes: bytes, user_language: str
    ) -> OrchestratorResult:
        # Pipeline тепер сам повертає готовий OrchestratorResult. Ніякого перепакування сирих dict.
        return await self.image_pipeline.execute(uow, image_bytes, user_language)
