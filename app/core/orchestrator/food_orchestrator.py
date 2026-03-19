from app.core.services.recognition_service import (
    ImageRecognitionPipeline,
    TextRecognitionPipeline,
)
from app.schemas.food import OrchestratorResult


class FoodOrchestrator:
    """
    Чистий фасад. Надає єдину точку входу для розпізнавання їжі.
    Уся бізнес-логіка інкапсульована у відповідних пайплайнах (SRP).
    Повертає строго типізований OrchestratorResult — жодних сирих dict.
    """

    @classmethod
    async def process_text_log(
        cls, uow, text: str, user_language: str = "uk"
    ) -> OrchestratorResult:
        items = await TextRecognitionPipeline.execute(uow, text, user_language)
        return OrchestratorResult(items=items)

    @classmethod
    async def process_image_log(
        cls, uow, image_bytes: bytes, user_language: str
    ) -> OrchestratorResult:
        raw = await ImageRecognitionPipeline.execute(uow, image_bytes, user_language)

        # raw — це dict з нестабільним контрактом.
        # Тут ми його "запечатуємо" у типізований об'єкт ОДИН РАЗ.
        return OrchestratorResult(
            barcode_found=raw.get("barcode_found", False),
            barcode=raw.get("barcode"),
            product=raw.get("product"),  # FoodItemDTO або None
            items=raw.get("items") or [],
        )
