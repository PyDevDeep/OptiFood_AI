from app.config import settings
from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    TextRecognitionPipeline,
)
from app.schemas.food import OrchestratorResult


class FoodOrchestrator:
    """
    Thin DI facade over the text and image recognition pipelines.

    process_text_log does not receive a uow — TextRecognitionPipeline manages
    its own DB access via IProductProvider.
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
