import logging
from typing import Any, Dict, Optional

import aiohttp

logger = logging.getLogger(__name__)


class OpenFoodFactsClient:
    """Чистий HTTP-клієнт. Жодної бізнес-логіки чи мапінгу."""

    BASE_URL = "https://world.openfoodfacts.org/api/v0/product"

    @classmethod
    async def fetch_raw_product(cls, barcode: str) -> Optional[Dict[str, Any]]:
        url = f"{cls.BASE_URL}/{barcode}.json"

        try:
            # Додаємо таймаут, щоб зовнішнє API не "підвісило" нашого воркера
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        return None

                    data = await response.json()
                    logger.info(f"OpenFoodFacts API: fetched barcode {barcode}, status: {data.get('status')}")
                    # OFF повертає status = 1, якщо продукт знайдено
                    if data.get("status") != 1:
                        return None

                    return data.get("product", {})

        except Exception as e:
            # Жодних print! Тільки системний логер.
            logger.error(f"OpenFoodFacts API Error (barcode: {barcode}): {e}")
            return None
