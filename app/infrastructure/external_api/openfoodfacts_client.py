import asyncio
import logging

import aiohttp

from app.core.ports.food_search import IExternalFoodClient
from app.schemas.food import FoodItemDTO

logger = logging.getLogger(__name__)


class OpenFoodFactsClient(IExternalFoodClient):
    BASE_URL = "https://world.openfoodfacts.org/api/v0/product"

    def __init__(self, session: aiohttp.ClientSession):
        self.session = session

    async def fetch_product(
        self, barcode: str, locale: str = "en"
    ) -> FoodItemDTO | None:
        url = f"{self.BASE_URL}/{barcode}.json"
        try:
            async with self.session.get(url) as response:
                # 1. Перевірка на помилки (включаючи 429)
                if response.status != 200:
                    if response.status == 429:
                        logger.error(
                            f"🚨 OFF RATE LIMIT (429): Забагато запитів для {barcode}. Блокування IP!"
                        )
                    else:
                        logger.error(f"OFF ERROR: HTTP {response.status} для {barcode}")
                    return None

                # 2. Якщо статус 200 - парсимо JSON
                data = await response.json()
                raw_product = data.get("product")
                if not raw_product:
                    return None

                # Мапінг відбувається в інфраструктурі!
                nutriments = raw_product.get("nutriments", {})
                raw_name = (
                    raw_product.get(f"product_name_{locale}")
                    or raw_product.get("product_name")
                    or raw_product.get("generic_name")
                )
                raw_brand = raw_product.get("brands") or raw_product.get("brand_owner")

                return FoodItemDTO(
                    name=raw_name or "Unknown",
                    brand=raw_brand,
                    barcode=barcode,
                    calories_per_100g=float(nutriments.get("energy-kcal_100g", 0.0)),
                    protein_per_100g=float(nutriments.get("proteins_100g", 0.0)),
                    fat_per_100g=float(nutriments.get("fat_100g", 0.0)),
                    carbs_per_100g=float(nutriments.get("carbohydrates_100g", 0.0)),
                    grams_per_unit=float(raw_product.get("product_quantity") or 100.0),
                    source="openfoodfacts",
                )
        except asyncio.TimeoutError:
            logger.warning(f"OFF: Таймаут для {barcode}. Перемикаємось на AI Vision.")
            return None
        except Exception as e:
            logger.error(f"OFF CRITICAL FALL: {type(e).__name__} - {e}")
            return None
