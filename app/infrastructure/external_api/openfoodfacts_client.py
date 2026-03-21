import asyncio
import logging

import aiohttp

from app.core.ports.food_search import IExternalFoodClient

logger = logging.getLogger(__name__)


class OpenFoodFactsClient(IExternalFoodClient):
    BASE_URL = "https://world.openfoodfacts.org/api/v0/product"

    def __init__(self, session: aiohttp.ClientSession):
        self.session = session

    async def fetch_raw_product(self, barcode: str) -> dict | None:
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
                logger.info(f"OFF SUCCESS: Отримано JSON для {barcode}")
                return data.get("product", {})

        except asyncio.TimeoutError:
            logger.warning(f"OFF: Таймаут для {barcode}. Перемикаємось на AI Vision.")
            return None
        except Exception as e:
            logger.error(f"OFF CRITICAL FALL: {type(e).__name__} - {e}")
            return None
