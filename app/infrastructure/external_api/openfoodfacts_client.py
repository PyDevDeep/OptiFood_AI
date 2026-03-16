import asyncio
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

        # Дебаг-таймаут 40 секунд
        timeout = aiohttp.ClientTimeout(total=11)

        headers = {"User-Agent": "OptiFoodAIBot/1.0 (MVP) - Telegram App"}

        try:
            async with aiohttp.ClientSession(
                timeout=timeout, headers=headers
            ) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        logger.error(f"OFF ERROR: HTTP {response.status} для {barcode}")
                        return None

                    data = await response.json()
                    logger.info(f"OFF SUCCESS: Отримано JSON для {barcode}")
                    return data.get("product", {})

        except asyncio.TimeoutError:
            logger.warning(f"OFF: Таймаут для {barcode}. Перемикаємось на AI Vision.")
            return None
        except aiohttp.ClientError as e:
            logger.warning(
                f"OFF: Мережева помилка ({barcode}): {e.__class__.__name__} {e}"
            )
            return None
        except Exception as e:
            logger.error(f"OFF CRITICAL FALL: {type(e).__name__} - {e}")
            return None
