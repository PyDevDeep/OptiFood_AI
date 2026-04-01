import io
import logging
from typing import Optional

import zxingcpp
from PIL import Image

logger = logging.getLogger(__name__)


def detect_barcode(image_bytes: bytes) -> Optional[str]:
    """Detect a barcode in the image bytes using zxing-cpp and return its text value."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            results = zxingcpp.read_barcodes(image)  # type: ignore[no-untyped-call]

            if results:
                return results[0].text  # type: ignore[no-any-return]

        return None

    except Exception as e:
        logger.error(f"Barcode detection error: {e}")
        return None
