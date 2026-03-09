from typing import Any, Dict, Optional

from app.core.services.nutrition_service import NutritionService
from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient


async def fetch_from_openfoodfacts(barcode: str) -> Optional[Dict[str, Any]]:
    """
    Фасад: отримує сирі дані через інфраструктуру та мапить через сервіс.
    Відповідає принципу Dependency Inversion.
    """
    # 1. Запит до зовнішнього світу (Інфраструктура)
    raw_data = await OpenFoodFactsClient.fetch_raw_product(barcode)

    if not raw_data:
        return None

    # 2. Мапінг та санітизація (Бізнес-логіка)
    return NutritionService.map_openfoodfacts_data(barcode, raw_data)
