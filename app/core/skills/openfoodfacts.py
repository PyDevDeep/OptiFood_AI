import logging

from pydantic import ValidationError

from app.core.skills.dto_builder import FoodItemMapper
from app.infrastructure.external_api.openfoodfacts_client import OpenFoodFactsClient
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


async def fetch_from_openfoodfacts(barcode: str) -> FoodItemDTO | None:
    """
    Фасад: отримує сирі дані через інфраструктуру та мапить через сервіс.
    Гарантує безпечне падіння (graceful degradation), якщо дані від OFF криві.
    """
    raw_data = await OpenFoodFactsClient.fetch_raw_product(barcode)

    if not raw_data:
        return None

    try:
        return FoodItemMapper.map_openfoodfacts_data(barcode, raw_data)
    except ValidationError as e:
        logger.warning(
            f"OFF: Дані штрихкоду {barcode} не пройшли валідацію DTO. Перемикаємось на AI. Помилка: {e}"
        )
        return None
    except Exception as e:
        logger.error(f"OFF: Помилка мапінгу для {barcode}: {e}")
        return None
