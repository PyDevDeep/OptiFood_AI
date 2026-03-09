import io
import logging
from typing import Optional

import zxingcpp
from PIL import Image

logger = logging.getLogger(__name__)


def detect_barcode(image_bytes: bytes) -> Optional[str]:
    """
    Скіл: Аналізує зображення на наявність штрих-коду за допомогою zxing-cpp.
    Використовує контекстний менеджер для запобігання витоку пам'яті.
    """
    try:
        # Контекстний менеджер гарантує виклик image.close()
        with Image.open(io.BytesIO(image_bytes)) as image:
            results = zxingcpp.read_barcodes(image)

            if results:
                return results[0].text

        return None

    except Exception as e:
        logger.error(f"Помилка при зчитуванні штрих-коду: {e}")
        return None
