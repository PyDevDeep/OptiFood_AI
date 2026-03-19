from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    TextRecognitionPipeline,
)


class FoodOrchestrator:
    """
    Чистий фасад. Надає єдину точку входу для розпізнавання їжі.
    Уся бізнес-логіка інкапсульована у відповідних пайплайнах (SRP).
    """

    @classmethod
    async def process_text_log(cls, uow, text: str, user_language: str = "uk") -> dict:
        items = await TextRecognitionPipeline.execute(uow, text, user_language)
        return {"items": items}

    @classmethod
    async def process_image_log(
        cls, uow, image_bytes: bytes, user_language: str
    ) -> dict:
        return await ImageRecognitionPipeline.execute(uow, image_bytes, user_language)
